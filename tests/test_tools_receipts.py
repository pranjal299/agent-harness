import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import receipts
from harness.tools.receipts import is_placeholder, receipt, removed_count
from harness.types import ToolCall

SRC = "def f(x):\n" + "".join(f"    y{i} = x + {i}\n" for i in range(10)) + "    return y9\n\n\ndef g():\n    return 1\n"


class PlaceholderTest(unittest.TestCase):
    def test_recognised(self):
        for line in ("# ... rest of the code unchanged ...", "    // ... existing code ...", "# ...",
                     "<!-- ... -->", "# (code omitted for brevity)", "# Remainder of the class is unchanged",
                     "{/* ... rest of component ... */}", "# <existing implementation>"):
            self.assertTrue(is_placeholder(line), line)

    def test_ordinary_comments(self):
        for line in ("# TODO: handle errors here...", "# returns a list of ...", "x = 1  # rest", "...",
                     "# the rest of the args are passed through", "#!/usr/bin/env python3", "    pass  # ..."):
            self.assertFalse(is_placeholder(line), line)

    def test_removed_count(self):
        self.assertEqual(removed_count("a\nb\nc\nd", "a\nX\nd"), 2)


class ReceiptTest(unittest.TestCase):
    def test_edit_region(self):
        new = SRC.replace("    y3 = x + 3\n", "    y3 = x * 3\n    y3 += 1\n")
        self.assertEqual(receipt("edit_file", SRC, new), "[changed lines 5-6 of 17 (+2 -1)]")

    def test_noop_and_whole_file(self):
        self.assertIn("no change", receipt("edit_file", SRC, SRC))
        self.assertIn("replaced the whole file: 16 lines before, 1 now", receipt("write_file", SRC, "x = 1\n"))
        self.assertEqual(receipt("write_file", None, "x"), "")

    def test_many_places(self):
        old = "\n".join(f"a{i}" for i in range(40))
        new = old.replace("a1\n", "b1\n").replace("a20\n", "b20\n").replace("a30\n", "b30\n")
        self.assertIn("3 places: lines 2, 21, 31", receipt("edit_file", old, new))


class MiddlewareTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)
        (self.ws / "m.py").write_text(SRC)
        self.a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full())
        self.a._execute_call(ToolCall("r", "read_file", {"path": "m.py"}))

    def call(self, name, args, cid="1"):
        return self.a._execute_call(ToolCall(cid, name, args))[1:]

    def test_lazy_edit_refused_then_allowed_on_repeat(self):
        old = "\n".join(SRC.splitlines()[:12])
        args = {"path": "m.py", "old_string": old,
                "new_string": "def f(x):\n    y0 = x - 1\n    # ... rest of the function unchanged ..."}
        out, err = self.call("edit_file", args)
        self.assertTrue(err)
        self.assertIn("placeholder comment", out)
        self.assertIn("delete 11 lines", out)
        self.assertEqual((self.ws / "m.py").read_text(), SRC)
        out, err = self.call("edit_file", args, "2")
        self.assertFalse(err, out)
        self.assertIn("# ... rest of the function unchanged ...", (self.ws / "m.py").read_text())

    def test_lazy_write_refused(self):
        lazy = "def f(x):\n    # ... existing code ...\n    return y9\n\n\ndef g():\n    return 2\n"
        out, err = self.call("write_file", {"path": "m.py", "content": lazy})
        self.assertTrue(err)
        self.assertEqual((self.ws / "m.py").read_text(), SRC)

    def test_small_or_new_file_not_refused(self):
        out, err = self.call("edit_file", {"path": "m.py", "old_string": "def g():\n    return 1",
                                           "new_string": "def g():\n    # ...\n    return 2"})
        self.assertFalse(err, out)
        out, err = self.call("write_file", {"path": "stub.py", "content": "def h():\n    # ... rest of the code\n    pass\n"}, "2")
        self.assertFalse(err, out)

    def test_receipt_and_noop(self):
        out, err = self.call("edit_file", {"path": "m.py", "old_string": "    return 1", "new_string": "    return 2"})
        self.assertFalse(err, out)
        self.assertIn("[changed lines 16 of 16 (+1 -1)]", out)
        out, err = self.call("write_file", {"path": "m.py", "content": (self.ws / "m.py").read_text()}, "2")
        self.assertIn("[no change", out)
        self.assertEqual(self.a.stats.get("edit_noops"), 1)

    def test_flags_off(self):
        a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full().without(receipts.RECEIPTS).without(receipts.GUARD))
        a._execute_call(ToolCall("r", "read_file", {"path": "m.py"}))
        _, out, err = a._execute_call(ToolCall("1", "write_file", {"path": "m.py", "content": "# ...\n"}))
        self.assertFalse(err, out)
        self.assertNotIn("[", out)


if __name__ == "__main__":
    unittest.main()
