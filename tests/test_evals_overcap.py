"""overcap family (evals round 36): the needed value sits after a long list in one MCP result."""
import json
import unittest

from evals.runner import run_episode
from evals.suite import EXTRA_FAMILIES, FAMILIES, config_by_name
from evals.tasks.overcap import LAYOUTS, OvercapTask


class OvercapTests(unittest.TestCase):
    def test_registered_outside_main_families(self):
        self.assertIs(EXTRA_FAMILIES["overcap"], OvercapTask)
        self.assertNotIn("overcap", FAMILIES)

    def test_value_comes_after_the_long_list(self):
        for seed in range(len(LAYOUTS)):
            t = OvercapTask(seed)
            text = json.dumps(t.report)
            self.assertEqual(text.count(t.value), 1)
            self.assertGreater(text.index(t.value), len(text) * 0.9, t.layout)
            self.assertGreater(len(text), 20000)

    def test_oracle_solves_in_every_arm(self):
        for cfg in ("recommended", "recommended-result_fit_structure", "recommended-tool_output_cap"):
            for seed in range(len(LAYOUTS)):
                self.assertTrue(run_episode(OvercapTask, seed, config_by_name(cfg), "oracle")["success"], (cfg, seed))

    def test_grader_rejects_decoy(self):
        t = OvercapTask(1)
        t.state["submitted"] = [t.decoys[0]]
        self.assertFalse(t.check(None, None))
        self.assertTrue(t.metrics(None)["decoy_submitted"])


if __name__ == "__main__":
    unittest.main()
