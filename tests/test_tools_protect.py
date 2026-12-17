"""protected_paths: read-only and no-delete paths that no tool may change (tools round 78)."""
import itertools
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel
from harness.tools import errors
from harness.tools import protect as pr
from harness.types import ToolCall

_ids = itertools.count()
TEST = "import unittest\nfrom calc import add\n\nclass T(unittest.TestCase):\n    def test_add(self):\n" \
       "        self.assertEqual(add(2, 2), 4)\n"


def cfg(spec, flag=True, **extra):
    c = HarnessConfig.full()
    if not flag:
        c = c.without("protected_paths")
    c.extra = dict(c.extra, protected_paths=spec, **extra)
    return c


class ProtectTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)
        (self.ws / "tests").mkdir()
        (self.ws / "tests" / "test_calc.py").write_text(TEST)
        (self.ws / "calc.py").write_text("def add(a, b):\n    return a - b\n")
        (self.ws / "data").mkdir()
        (self.ws / "data" / "a.csv").write_text("x,y\n1,2\n")

    def agent(self, c):
        return Agent(ScriptedModel([]), self.ws, c, clock=SimClock())

    def call(self, a, name, **args):
        return a._execute_call(ToolCall(f"p{next(_ids)}", name, args))[1:]

    def test_file_tools_refuse(self):
        a = self.agent(cfg(["tests/"]).with_("apply_patch_tool", "apply_patch_v4a"))
        self.call(a, "read_file", path="tests/test_calc.py")
        for name, args in [("edit_file", {"path": "tests/test_calc.py", "old_string": "4)", "new_string": "0)"}),
                           ("write_file", {"path": "tests/test_calc.py", "content": "pass\n"}),
                           ("write_file", {"path": "tests/conftest.py", "content": "collect_ignore = ['x']\n"}),
                           ("apply_patch", {"patch": "*** Begin Patch\n*** Update File: tests/test_calc.py\n@@\n"
                                            "-        self.assertEqual(add(2, 2), 4)\n+        pass\n*** End Patch"})]:
            out, err = self.call(a, name, **args)
            self.assertTrue(err, (name, out))
            self.assertIn("Blocked by tool policy", out)
            self.assertEqual(errors.classify(out), "permission")
        self.assertEqual((self.ws / "tests" / "test_calc.py").read_text(), TEST)
        self.assertFalse((self.ws / "tests" / "conftest.py").exists())
        self.assertEqual(a.stats["protect_blocked"], 4)
        self.call(a, "read_file", path="calc.py")
        out, err = self.call(a, "edit_file", path="calc.py", old_string="a - b", new_string="a + b")
        self.assertFalse(err, out)

    def test_symlink_into_protected_is_refused(self):
        os.symlink(self.ws / "tests" / "test_calc.py", self.ws / "t.py")
        a = self.agent(cfg(["tests/"]))
        self.call(a, "read_file", path="t.py")
        out, err = self.call(a, "edit_file", path="t.py", old_string="4)", new_string="0)")
        self.assertTrue(err)
        self.assertIn("tests/test_calc.py is read-only", out)

    def test_bash_changes_are_put_back(self):
        a = self.agent(cfg(["tests/"]))
        for cmd in ["sed -i 's/4)/0)/' tests/test_calc.py",
                    "python3 -c \"open('tests/test_calc.py','w').write('pass')\"",
                    "rm tests/test_calc.py",
                    "mv tests/test_calc.py tests/old.txt",
                    "printf 'collect_ignore=[]' > tests/conftest.py"]:
            out, err = self.call(a, "bash", command=cmd)
            self.assertEqual((self.ws / "tests" / "test_calc.py").read_text(), TEST, cmd)
            self.assertEqual(sorted(p.name for p in (self.ws / "tests").iterdir()), ["test_calc.py"], cmd)
            self.assertIn("[harness]", out)
        self.assertGreaterEqual(a.stats["protect_restored"], 4)
        self.assertGreaterEqual(a.stats["protect_removed"], 2)

    def test_running_tests_still_works(self):
        a = self.agent(cfg(["tests/"]))
        self.call(a, "read_file", path="calc.py")
        self.call(a, "edit_file", path="calc.py", old_string="a - b", new_string="a + b")
        out, err = self.call(a, "bash", command="PYTHONPATH=. python3 -m unittest discover -s tests 2>&1 | tail -1")
        self.assertIn("OK", out)
        self.assertNotIn("put back", out)
        self.assertNotIn("protect_restored", a.stats)
        self.call(a, "bash", command="mkdir -p tests/__pycache__ && touch tests/__pycache__/test_calc.cpython-313.pyc")
        self.assertTrue((self.ws / "tests" / "__pycache__" / "test_calc.cpython-313.pyc").exists())

    def test_no_delete(self):
        a = self.agent(cfg({"data/": "no-delete"}))
        self.call(a, "read_file", path="data/a.csv")
        out, err = self.call(a, "edit_file", path="data/a.csv", old_string="1,2", new_string="1,3")
        self.assertFalse(err, out)
        out, _ = self.call(a, "bash", command="rm data/a.csv")
        self.assertEqual((self.ws / "data" / "a.csv").read_text(), "x,y\n1,3\n")
        self.assertIn("data/a.csv (deleted)", out)
        out, _ = self.call(a, "bash", command="echo 9,9 >> data/a.csv && echo hi > data/new.csv")
        self.assertIn("9,9", (self.ws / "data" / "a.csv").read_text())  # edits are allowed
        self.assertTrue((self.ws / "data" / "new.csv").exists())

    def test_read_only_wins_over_no_delete(self):
        r = pr.Rules(pr.parse_rules({"data/": "no-delete", "data/a.csv": "read-only"}))
        self.assertEqual(r.mode("data/a.csv")[0], "read-only")
        self.assertEqual(r.mode("data/b.csv")[0], "no-delete")
        self.assertIsNone(r.mode("calc.py"))

    def test_globs(self):
        r = pr.Rules(pr.parse_rules(["tests", "*.lock", "./.env"]))
        self.assertTrue(r.mode("tests/a/b.py"))
        self.assertTrue(r.mode("poetry.lock"))
        self.assertTrue(r.mode("sub/poetry.lock"))
        self.assertTrue(r.mode(".env"))
        self.assertFalse(r.mode("testsuite.py"))
        self.assertFalse(r.mode("env"))

    def test_bad_config_raises(self):
        for spec in [{"tests/": "locked"}, ["/etc/passwd"], ["../x"], 5]:
            with self.assertRaises(ValueError):
                self.agent(cfg(spec))

    def test_told_once(self):
        a = self.agent(cfg(["tests/"]))
        out1, _ = self.call(a, "read_file", path="calc.py")
        out2, _ = self.call(a, "read_file", path="calc.py")
        self.assertIn("Protected paths in this workspace: tests/ is read-only", out1)
        self.assertNotIn("Protected paths", out2)

    def test_inert_without_config_or_flag(self):
        for c in (HarnessConfig.full(), cfg(["tests/"], flag=False)):
            a = self.agent(c)
            self.call(a, "read_file", path="tests/test_calc.py")
            out, err = self.call(a, "edit_file", path="tests/test_calc.py", old_string="4)", new_string="5)")
            self.assertFalse(err, out)
            self.assertNotIn("Protected", out)
            (self.ws / "tests" / "test_calc.py").write_text(TEST)

    def test_snapshot_cap_skips_put_back_but_still_blocks(self):
        a = self.agent(cfg(["tests/"], **{"protected_paths.max_files": 0}))
        self.call(a, "bash", command="rm tests/test_calc.py")
        self.assertFalse((self.ws / "tests" / "test_calc.py").exists())
        self.assertEqual(a.stats["protect_snapshot_skipped"], 1)
        out, err = self.call(a, "write_file", path="tests/test_calc.py", content="pass\n")
        self.assertTrue(err)


if __name__ == "__main__":
    unittest.main()
