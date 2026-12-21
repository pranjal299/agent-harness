"""Hardened variants (evals/hardened.py). Round 30."""
import unittest

from evals.hardened import KNOBS, accept, hardened
from evals.suite import FAMILIES
from evals.userstyle import style_family


class HardenedTests(unittest.TestCase):
    def test_names_resolve_and_scale_the_knobs(self):
        cls = style_family("needle@hard2")
        self.assertEqual(cls.lines_per_log, 2 * FAMILIES["needle"].lines_per_log)
        self.assertEqual(cls.family, "needle@hard2")
        b = hardened("bugfix", "hard3")
        self.assertEqual((b.n_bugs, b.max_steps), (FAMILIES["bugfix"].n_bugs + 2, FAMILIES["bugfix"].max_steps + 12))
        self.assertIs(hardened("needle", "hard2"), cls)
        self.assertIsNone(hardened("needle", "hard7"))
        self.assertIsNone(hardened("stale", "hard2"))
        self.assertNotIn("needle@hard2", FAMILIES)
        for base in KNOBS:
            self.assertIn(base, FAMILIES)

    def test_accept_rule(self):
        def recs(rates):
            out = []
            for p, k in rates.items():
                out += [{"config": "recommended", "profile": p, "success": i < k} for i in range(20)]
            return out
        self.assertTrue(accept(recs({"weak": 15, "mid": 19, "strong": 20}), True)["accepted"])
        self.assertFalse(accept(recs({"weak": 20, "mid": 20, "strong": 20}), True)["accepted"])  # still saturated
        self.assertFalse(accept(recs({"weak": 0, "mid": 1, "strong": 1}), True)["accepted"])     # floor
        self.assertFalse(accept(recs({"weak": 10, "mid": 15, "strong": 18}), False)["accepted"])  # gold fails


if __name__ == "__main__":
    unittest.main()
