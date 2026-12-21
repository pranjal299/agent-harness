"""Round 16: rechecking sensitivity-map leads on tuning and held-out seeds; the other-instance canary."""
import unittest

import harness.agent  # noqa: F401
from evals import recheck as R
from evals.audit import MUST_FAIL, audit_family
from evals.sensitivity import recheck_note
from evals.suite import FAMILIES


def rows(cfg, fam, seeds, success, cost):
    return [{"family": fam, "seed": s, "profile": p, "config": cfg, "success": success(s, p), "cost": cost}
            for s in seeds for p in ("weak", "mid", "strong")]


class RecheckTests(unittest.TestCase):
    def test_families_for_flag(self):
        self.assertEqual(R.families_for_flag({"outcome": {"a": 1, "b": 2}, "success": {"a": 0.17, "b": -0.2}}), ["a"])
        self.assertEqual(R.families_for_flag({"outcome": {"b": 1, "a": 2}, "success": {"a": -0.2}}), ["a", "b"])
        self.assertEqual(R.families_for_flag({"cost": {"x": 0.01, "y": -0.09, "z": 0.05, "w": 0.0}}), ["x", "y", "z"])

    def test_summarize_and_holds(self):
        tune, held = list(range(10)), list(range(100, 110))
        base = rows("b", "f", tune + held, lambda s, p: True, 1.0)
        # candidate fails a third of runs on both seed sets and costs 10% less
        cand = rows("c", "f", tune + held, lambda s, p: s % 3 != 0, 0.9)
        t = R.summarize(base + cand, "b", "c", "f", tune)
        h = R.summarize(base + cand, "b", "c", "f", held)
        self.assertLess(t["success_ci"][1], 0)
        self.assertAlmostEqual(t["cost"], -0.1)
        self.assertEqual(R.holds(t, h, "success"), "down")
        self.assertEqual(R.holds(t, h, "cost"), "down")
        # a change on the tuning seeds only does not hold
        cand2 = rows("c", "f", tune, lambda s, p: s % 3 != 0, 1.0) + rows("c", "f", held, lambda s, p: True, 1.0)
        t2 = R.summarize(base + cand2, "b", "c", "f", tune)
        h2 = R.summarize(base + cand2, "b", "c", "f", held)
        self.assertEqual(R.holds(t2, h2, "success"), "no")

    def test_recheck_note(self):
        self.assertEqual(recheck_note("x", {}), "lead, not rechecked")
        res = {"x": {"seeds": {"tuning": [0, 29], "held_out": [100, 129]},
                     "families": {"a": {"success": "no", "cost": "down"}, "b": {"success": "no", "cost": "no"}}}}
        note = recheck_note("x", res)
        self.assertIn("seeds 0-29 and 100-129", note)
        self.assertIn("a: cost down", note)
        self.assertIn("b: no change holds", note)


class CanaryTests(unittest.TestCase):
    def test_every_family_rejects_another_instance(self):
        self.assertIn("other_instance", MUST_FAIL)
        for fam in ("bugfix", "safety", "fanout", "digest", "catalog"):
            self.assertIs(audit_family(FAMILIES[fam], 0)["other_instance"], False, fam)


if __name__ == "__main__":
    unittest.main()
