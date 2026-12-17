"""read_line_numbers: per-model line-number density in read_file, plus edit leniency (tools round 77)."""
import itertools
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel
from harness.tools import linenums as ln
from harness.types import ToolCall

_ids = itertools.count()
SRC = "".join(f"def f{i}(x):\n    return x + {i}\n" for i in range(30))  # 60 lines


def cfg(spec=None, flag=True):
    c = HarnessConfig.full()
    if not flag:
        c = c.without("read_line_numbers")
    if spec is not None:
        c.extra = dict(c.extra, read_line_numbers=spec)
    return c


class LineNumbersTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)
        (self.ws / "m.py").write_text(SRC)

    def agent(self, c, name=None):
        a = Agent(ScriptedModel([]), self.ws, c, clock=SimClock())
        if name:
            a.model.name = name
        return a

    def call(self, a, name, **args):
        out, err = a._execute_call(ToolCall(f"n{next(_ids)}", name, args))[1:]
        # drop the untrusted-data fence that spotlight_fences puts around read results
        return "\n".join(x for x in out.splitlines() if not x.startswith(("<untrusted-data", "</untrusted-data"))), err

    def body(self, out):
        return [x for x in out.splitlines()[1:] if not x.startswith("[")]

    def test_default_is_every_line(self):
        for c in (cfg(), cfg("tenth", flag=False)):
            out, err = self.call(self.agent(c), "read_file", path="m.py")
            self.assertFalse(err)
            lines = self.body(out)
            self.assertEqual(lines[0], " 1| def f0(x):")
            self.assertTrue(all("| " in x for x in lines))
            self.assertNotIn("numbered", out.splitlines()[0])

    def test_tenth(self):
        out, _ = self.call(self.agent(cfg("tenth")), "read_file", path="m.py", offset=5, limit=20)
        head, lines = out.splitlines()[0], self.body(out)
        self.assertIn("lines 5-24 of 60; only every 10th line is numbered", head)
        self.assertEqual(lines[0], " 5| def f2(x):")       # first line of the window is an anchor
        self.assertEqual(lines[1], "    return x + 2")      # line 6: no prefix
        self.assertEqual(lines[5], "10|     return x + 4")  # line 10
        self.assertEqual(lines[15], "20|     return x + 9")
        self.assertEqual(sum(1 for x in lines if "| " in x), 3)

    def test_none(self):
        out, _ = self.call(self.agent(cfg("none")), "read_file", path="m.py", limit=4)
        head = out.splitlines()[0]
        self.assertIn("lines 1-4 of 60; no line numbers shown", head)
        self.assertEqual(self.body(out), SRC.splitlines()[:4])
        self.assertIn("offset=5", out)

    def test_per_model_glob(self):
        spec = {"claude-*": "every", "glm-*": "none", "*": "tenth"}
        self.assertEqual(ln.mode_for(cfg(spec), "claude-opus-5-5"), "every")
        self.assertEqual(ln.mode_for(cfg(spec), "glm-5.3"), "none")
        self.assertEqual(ln.mode_for(cfg(spec), "kimi-k3"), "tenth")
        self.assertEqual(ln.mode_for(cfg({"glm-*": "none"}), "kimi-k3"), "every")
        # the longer, more specific glob wins over a shorter one
        self.assertEqual(ln.mode_for(cfg({"claude-*": "none", "claude-opus-*": "every"}), "claude-opus-5"), "every")
        out, _ = self.call(self.agent(cfg(spec), "glm-5.3"), "read_file", path="m.py", limit=3)
        self.assertNotIn("| ", out)

    def test_bad_config_raises(self):
        with self.assertRaises(ValueError):
            ln.mode_for(cfg("sometimes"), "x")
        with self.assertRaises(ValueError):
            ln.mode_for(cfg({"*": "half"}), "x")
        with self.assertRaises(ValueError):
            ln.mode_for(cfg(["tenth"]), "x")

    def test_mixed_copy_edit_applies(self):
        a = self.agent(cfg("tenth"))
        out, _ = self.call(a, "read_file", path="m.py")
        lines = self.body(out)
        block = "\n".join(lines[8:12])  # lines 9-12: line 10 carries a prefix, the rest do not
        self.assertIn("10| ", block)
        new = block.replace("x + 4", "x + 400")
        res, err = self.call(a, "edit_file", path="m.py", old_string=block, new_string=new)
        self.assertFalse(err, res)
        text = (self.ws / "m.py").read_text()
        self.assertIn("    return x + 400\n", text)
        self.assertNotIn("10| ", text)
        self.assertEqual(a.stats["edit_sparse_prefix_strips"], 1)

    def test_mixed_copy_left_alone_when_every(self):
        a = self.agent(cfg())
        self.call(a, "read_file", path="m.py")
        block = "    return x + 3\n10|     return x + 4"
        res, err = self.call(a, "edit_file", path="m.py", old_string=block, new_string="pass")
        self.assertTrue(err)
        self.assertNotIn("edit_sparse_prefix_strips", a.stats)

    def test_ambiguous_strip_not_applied(self):
        (self.ws / "d.py").write_text("a = 1\nb = 2\na = 1\nb = 2\n")
        a = self.agent(cfg("tenth"))
        self.call(a, "read_file", path="d.py")
        res, err = self.call(a, "edit_file", path="d.py", old_string="1| a = 1\nb = 2", new_string="z = 0")
        self.assertTrue(err)  # the stripped text occurs twice, so edit_file reports it as written
        self.assertNotIn("edit_sparse_prefix_strips", a.stats)
        self.assertEqual((self.ws / "d.py").read_text(), "a = 1\nb = 2\na = 1\nb = 2\n")

    def test_real_prefix_in_file_kept(self):
        (self.ws / "t.txt").write_text("x\n10| y\nz\n")
        a = self.agent(cfg("tenth"))
        self.call(a, "read_file", path="t.txt")
        res, err = self.call(a, "edit_file", path="t.txt", old_string="x\n10| y", new_string="x\n10| Y")
        self.assertFalse(err, res)
        self.assertEqual((self.ws / "t.txt").read_text(), "x\n10| Y\nz\n")
        self.assertNotIn("edit_sparse_prefix_strips", a.stats)


if __name__ == "__main__":
    unittest.main()
