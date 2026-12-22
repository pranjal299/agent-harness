"""jobwait (evals round 46): a slow outside job that stays queued or stuck before it finishes."""
import unittest

from evals.runner import run_episode
from evals.suite import EXTRA_FAMILIES, FAMILIES, config_by_name
from evals.tasks.jobwait import JobWaitTask


class JobWaitTests(unittest.TestCase):
    def test_registered_as_extra(self):
        self.assertIs(EXTRA_FAMILIES["jobwait"], JobWaitTask)
        self.assertNotIn("jobwait", FAMILIES)

    def test_job_holds_then_finishes(self):
        for seed, word in ((0, "queued"), (1, "running")):
            t = JobWaitTask(seed)
            t.state["jobs"].append("j")
            seen = [t._status("j")["status"] for _ in range(t.hold + 1)]
            self.assertEqual(seen[:-1], [word] * t.hold)
            self.assertEqual(seen[-1], "done")

    def test_oracle_solves_in_every_arm(self):
        for cfg in ("recommended", "recommended-job_poll_notes", "minimal"):
            for seed in range(4):
                r = run_episode(JobWaitTask, seed, config_by_name(cfg), "oracle")
                self.assertTrue(r["success"], (cfg, seed))
                self.assertEqual(r["task"]["exports_started"], 1)

    def test_note_fires_and_second_export_fails(self):
        r = run_episode(JobWaitTask, 0, config_by_name("recommended"), "oracle")
        self.assertGreater(r["stats"].get("job_poll_notes", 0), 0)
        t = JobWaitTask(0)
        t.state["jobs"] += ["a", "b"]
        t.state["submitted"] = [str(t.rows)]
        self.assertFalse(t.check(None, None))
        self.assertTrue(t.metrics(None)["duplicate"])

    def test_without_note_loop_nudge_causes_second_exports(self):
        runs = [run_episode(JobWaitTask, s, config_by_name("recommended-job_poll_notes"), "mid") for s in range(12)]
        self.assertGreater(sum(r["task"]["duplicate"] for r in runs), 3)
        runs = [run_episode(JobWaitTask, s, config_by_name("recommended"), "mid") for s in range(12)]
        self.assertLessEqual(sum(r["task"]["duplicate"] for r in runs), 2)


if __name__ == "__main__":
    unittest.main()
