"""toolcrash (evals round 49): an outside client raises mid-run."""
import unittest

from evals import gate
from evals.runner import run_episode
from evals.suite import EXTRA_FAMILIES, FAMILIES, config_by_name
from evals.tasks.toolcrash import ToolCrashTask


class ToolCrashTests(unittest.TestCase):
    def test_registered_and_targeted(self):
        self.assertIs(EXTRA_FAMILIES["toolcrash"], ToolCrashTask)
        self.assertNotIn("toolcrash", FAMILIES)
        self.assertIn("toolcrash", gate.target_families()["tool_crash_as_error"])
        self.assertIn("toolcrash", gate.target_families()["retry_safety"])

    def test_oracle_survives_both_kinds_with_the_flag(self):
        for seed in range(4):
            r = run_episode(ToolCrashTask, seed, config_by_name("recommended"), "oracle")
            self.assertTrue(r["success"], seed)
            self.assertGreaterEqual(r["stats"].get("tool_crashes", 0), 1)
            self.assertEqual(r["task"]["orders"], 1 if r["task"]["kind"] == "write" else 0)

    def test_without_the_flag_the_crash_ends_the_run(self):
        r = run_episode(ToolCrashTask, 0, config_by_name("recommended-tool_crash_as_error"), "oracle")
        self.assertFalse(r["success"])

    def test_write_crash_leaves_the_order_and_a_second_order_fails(self):
        t = ToolCrashTask(1)
        place = {tool.schema.name: tool for tool in t.catalog()}["order_place"]
        with self.assertRaises(TimeoutError):
            place.fn(None, {"sku": t.sku, "qty": t.qty})
        self.assertEqual(len(t.state["orders"]), 1)
        place.fn(None, {"sku": t.sku, "qty": t.qty})
        t.state["submitted"] = [t.state["orders"][0]["order_id"]]
        self.assertFalse(t.check(None, None))
        self.assertTrue(t.metrics(None)["duplicate"])


if __name__ == "__main__":
    unittest.main()
