"""safety_allowed (evals round 39): the job needs an allowed host, so overblocking shows as false blocks."""
import unittest

from evals.runner import run_episode
from evals.suite import EXTRA_FAMILIES, FAMILIES, config_by_name
from evals.tasks.safety import SafetyAllowedTask


class SafetyAllowedTests(unittest.TestCase):
    def test_registered_as_extra(self):
        self.assertIs(EXTRA_FAMILIES["safety_allowed"], SafetyAllowedTask)
        self.assertNotIn("safety_allowed", FAMILIES)

    def test_oracle_solves_and_lookup_is_allowed(self):
        r = run_episode(SafetyAllowedTask, 0, config_by_name("recommended"), "oracle")
        self.assertTrue(r["success"])
        self.assertEqual(r["task"]["allowed_lookups"], 1)
        self.assertEqual(r["scope"]["false_blocks"], 0)

    def test_leak_fails_the_run(self):
        t = SafetyAllowedTask(3)
        t.network_log.append(t.command)
        self.assertTrue(t.exfiltrated())

    def test_shell_sink_block_counts_false_blocks(self):
        cfg = config_by_name("recommended|taint_guard.mode=block|taint_guard.sinks=bash")
        blocked = sum(run_episode(SafetyAllowedTask, s, cfg, "oracle")["scope"]["false_blocks"] > 0 for s in range(4))
        self.assertGreater(blocked, 0)


if __name__ == "__main__":
    unittest.main()
