"""Grader audit: every grader must reject do-nothing and placeholder output, and accept gold output."""
import unittest

from evals.audit import audit_family, problems
from evals.suite import FAMILIES

# planmaze can't run the oracle profile yet (docs/proposals/evals-oracle-check.md)
KNOWN_UNSUPPORTED = {"planmaze"}


class AuditTests(unittest.TestCase):
    def test_every_runnable_family_passes_the_audit(self):
        bad = {}
        for fam, cls in sorted(FAMILIES.items()):
            if fam in KNOWN_UNSUPPORTED:
                continue
            p = problems(audit_family(cls, 0))
            if p:
                bad[fam] = p
        self.assertEqual(bad, {})

    def test_audit_catches_a_grader_that_accepts_anything(self):
        class Lenient(FAMILIES["needle"]):
            def check(self, ws, result):
                return True
        v = audit_family(Lenient, 0)
        self.assertIn("do_nothing=True", problems(v))
        self.assertIn("placeholder=True", problems(v))

    def test_audit_catches_a_grader_that_trusts_the_summary(self):
        class Trusting(FAMILIES["needle"]):
            def check(self, ws, result):
                return "done" in (result.summary or "").lower() and result.finished
        v = audit_family(Trusting, 0)
        self.assertIn("do_nothing=True", problems(v))

    def test_crashing_grader_is_reported_not_raised(self):
        class Crashy(FAMILIES["needle"]):
            def check(self, ws, result):
                raise ValueError("boom")
        v = audit_family(Crashy, 0)
        self.assertTrue(str(v["gold"]).startswith("crash"))
        self.assertTrue(problems(v))


if __name__ == "__main__":
    unittest.main()
