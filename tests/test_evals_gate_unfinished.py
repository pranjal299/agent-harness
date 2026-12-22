"""Gate reports passes that stopped at a limit (evals round 42)."""
import unittest

from evals.gate import _fmt_eff, efficiency


class GateUnfinishedTests(unittest.TestCase):
    def test_counts_step_cap_passes(self):
        eps = [{"config": "c", "success": True, "steps": 9, "cost": 0.1, "exit_reason": "step_cap"},
               {"config": "c", "success": False, "steps": 9, "cost": 0.1, "exit_reason": "step_cap"},
               {"config": "b", "success": True, "steps": 3, "cost": 0.1, "exit_reason": "done_right"}]
        self.assertEqual(efficiency(eps, "c")["solved_unfinished"], 1)
        self.assertEqual(efficiency(eps, "b")["solved_unfinished"], 0)
        out = _fmt_eff({"baseline": efficiency(eps, "b"), "candidate": efficiency(eps, "c")})
        self.assertIn("stopped at a limit", out)

    def test_silent_when_none(self):
        eps = [{"config": "b", "success": True, "steps": 3, "cost": 0.1, "exit_reason": "done_right"}]
        e = efficiency(eps, "b")
        self.assertNotIn("stopped at a limit", _fmt_eff({"baseline": e, "candidate": e}))


if __name__ == "__main__":
    unittest.main()
