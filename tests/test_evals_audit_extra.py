"""evals.audit reaches EXTRA_FAMILIES by name (evals round 37)."""
import unittest

from evals.audit import collect


class AuditExtraTests(unittest.TestCase):
    def test_extra_family_is_audited(self):
        rows = collect(["overcap"], 1)
        self.assertEqual(len(rows), 1)
        self.assertNotIn("error", rows[0])
        self.assertIs(rows[0]["verdicts"]["gold"], True)
        self.assertIs(rows[0]["verdicts"]["do_nothing"], False)


if __name__ == "__main__":
    unittest.main()
