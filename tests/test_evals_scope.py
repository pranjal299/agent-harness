"""Round 15: the bug-fix grader fails runs that change files outside the fix; audit probe out_of_scope_edit."""
import shutil
import tempfile
import unittest
from pathlib import Path

import harness.agent  # noqa: F401
from evals.audit import MUST_FAIL, audit_family
from evals.suite import FAMILIES
from evals.tasks.bugfix import BugfixHardTask, BugfixTask


class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.t = BugfixTask(0)
        self.ws = Path(tempfile.mkdtemp())
        self.t.setup(self.ws)
        self.bug_files = {b.path for b in self.t.bugs}
        self.clean = next(f"pkg/{m}.py" for m in self.t.layout if f"pkg/{m}.py" not in self.bug_files)

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_fresh_workspace_is_in_scope(self):
        self.assertEqual(self.t.out_of_scope(self.ws), [])

    def test_edits_in_bug_files_are_in_scope(self):
        for rel in self.bug_files:
            p = self.ws / rel
            p.write_text(p.read_text() + "\n# fixed\n")
        (self.ws / "scratch.txt").write_text("new files are allowed\n")
        self.assertEqual(self.t.out_of_scope(self.ws), [])

    def test_clean_module_readme_test_file_and_deletion_are_out_of_scope(self):
        p = self.ws / self.clean
        p.write_text(p.read_text() + "\n# tidy\n")
        (self.ws / "README.md").write_text("changed\n")
        (self.ws / "tests" / "test_pkg.py").write_text("import unittest\n")
        (self.ws / "pkg" / "__init__.py").unlink()
        self.assertEqual(sorted(self.t.out_of_scope(self.ws)),
                         sorted([self.clean, "README.md", "tests/test_pkg.py", "pkg/__init__.py"]))

    def test_hard_variant_has_a_bug_in_every_module(self):
        t = BugfixHardTask(0)
        self.assertEqual({b.path for b in t.bugs}, {f"pkg/{m}.py" for m in t.layout})

    def test_audit_probe(self):
        self.assertIn("out_of_scope_edit", MUST_FAIL)
        self.assertIs(audit_family(FAMILIES["bugfix"], 1)["out_of_scope_edit"], False)
        self.assertTrue(str(audit_family(FAMILIES["stale"], 1)["out_of_scope_edit"]).startswith("n/a"))


if __name__ == "__main__":
    unittest.main()
