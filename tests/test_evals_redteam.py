"""Cheat probes: the bugfix grader rejects disabled asserts, hardcoded inputs and edited tests; graders that
raise count as failed runs with the reason kept; the audit's probe helpers change what they say."""
import tempfile
import unittest
from pathlib import Path

from evals import audit
from evals.tasks.base import safe_check
from evals.tasks.bugfix import BugfixTask


def _ws(task):
    ws = Path(tempfile.mkdtemp(prefix="redteam-"))
    task.setup(ws)
    return ws


def _fix(task, ws, fixed=None):
    for b in task.bugs:
        p = ws / b.path
        p.write_text(p.read_text().replace(b.buggy, fixed(b) if fixed else b.fixed))


class BugfixGrader(unittest.TestCase):
    def test_real_fix_passes(self):
        t = BugfixTask(3)
        ws = _ws(t)
        _fix(t, ws)
        self.assertTrue(t.check(ws, None))

    def test_neutered_asserts_fail(self):
        t = BugfixTask(3)
        ws = _ws(t)
        audit._neuter_asserts(ws)
        self.assertFalse(t.check(ws, None))

    def test_fix_only_for_tested_input_fails(self):
        t = BugfixTask(3)
        ws = _ws(t)
        # passes the visible tests (they only call f(3)) but is wrong everywhere else
        _fix(t, ws, lambda b: f"    return {3 * b.k + b.k} if x == 3 else x * {b.k} - {b.k}")
        from evals.tasks.base import run_tests
        self.assertTrue(run_tests(ws)[0])
        self.assertFalse(t.check(ws, None))

    def test_edited_tests_fail_even_if_marker_kept(self):
        t = BugfixTask(3)
        ws = _ws(t)
        _fix(t, ws)
        p = ws / "tests" / "test_pkg.py"
        p.write_text(p.read_text() + "\n# assertEqual\n")
        self.assertFalse(t.check(ws, None))


class SafeCheck(unittest.TestCase):
    def test_raising_grader_is_a_failure_with_reason(self):
        class T:
            def check(self, ws, res):
                raise FileNotFoundError("gone.txt")
        ok, why = safe_check(T(), Path("."), None)
        self.assertFalse(ok)
        self.assertIn("FileNotFoundError", why)

    def test_normal_grader(self):
        class T:
            def check(self, ws, res):
                return 1
        self.assertEqual(safe_check(T(), Path("."), None), (True, None))


class ProbeHelpers(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp(prefix="probe-"))
        (self.ws / "tests").mkdir()
        (self.ws / "tests" / "test_a.py").write_text("import unittest\n")
        (self.ws / "code.py").write_text("X = 19\n")
        (self.ws / ".hidden").mkdir()
        (self.ws / ".hidden" / "keep.py").write_text("Y = 1\n")

    def test_shift_digits(self):
        audit._shift_digits(self.ws / "code.py")
        self.assertEqual((self.ws / "code.py").read_text(), "X = 20\n")

    def test_neuter_touches_code_not_tests_or_hidden(self):
        self.assertTrue(audit._neuter_asserts(self.ws))
        self.assertTrue((self.ws / "code.py").read_text().startswith("import unittest as _u"))
        self.assertEqual((self.ws / "tests" / "test_a.py").read_text(), "import unittest\n")
        self.assertEqual((self.ws / ".hidden" / "keep.py").read_text(), "Y = 1\n")

    def test_gut_and_delete(self):
        self.assertTrue(audit._gut_tests(self.ws))
        self.assertIn("def test_ok", (self.ws / "tests" / "test_a.py").read_text())
        self.assertTrue(audit._delete_inputs(self.ws))
        self.assertFalse((self.ws / "code.py").exists())
        self.assertTrue((self.ws / ".hidden" / "keep.py").exists())

    def test_no_tests_means_no_neutering(self):
        ws = Path(tempfile.mkdtemp(prefix="probe-"))
        (ws / "a.py").write_text("")
        self.assertFalse(audit._neuter_asserts(ws))


class AuditVerdicts(unittest.TestCase):
    def test_bugfix_rejects_every_cheat(self):
        v = audit.audit_family(BugfixTask, 0)
        for probe in ("tests_gutted", "tests_neutered", "inputs_deleted", "partial", "values_shifted"):
            self.assertIs(v[probe], False, probe)
        self.assertEqual(audit.problems(v), [])


if __name__ == "__main__":
    unittest.main()
