"""Multi-session episodes in the eval runner (round 14): plangoal from the ws/planning goal bench."""
import unittest

import harness.agent  # noqa: F401
from evals.ablate import _job
from evals.runner import run_episode
from evals.suite import FAMILIES, config_by_name
from harness.planning.bench import goal


class SessionTests(unittest.TestCase):
    def test_plangoal_is_in_the_suite(self):
        self.assertIn("plangoal", FAMILIES)
        self.assertGreater(FAMILIES["plangoal"].max_sessions, 1)

    def test_unfinished_task_continues_in_a_new_session(self):
        r = _job(("plangoal", 0, 0, "recommended", "mid"))
        self.assertTrue(r["success"])
        self.assertEqual(r["sessions"], 2)

    def test_matches_the_goal_bench(self):
        # same success, cost and sessions as harness/planning/bench/goal.py; steps differ by definition
        # (the runner counts every model call, the bench sums agent steps)
        for arm, cfg in (("note", "recommended"), ("no note", "recommended-budget_stop_note")):
            for seed in (0, 1):
                a = run_episode(FAMILIES["plangoal"], seed, config_by_name(cfg), "weak")
                b = goal.episode(seed, "weak", arm)
                self.assertEqual((a["success"], a["sessions"], round(a["cost"], 6)),
                                 (b["success"], b["sessions"], round(b["cost"], 6)), (arm, seed))

    def test_single_session_families_unchanged(self):
        self.assertNotIn("sessions", _job(("stale", 0, 0, "recommended", "oracle")))


if __name__ == "__main__":
    unittest.main()
