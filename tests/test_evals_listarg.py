"""listarg (evals round 48): a list argument sent as one comma string; families that name their target flag."""
import unittest

from evals import gate
from evals.runner import run_episode
from evals.suite import EXTRA_FAMILIES, FAMILIES, config_by_name
from evals.tasks.listarg import ListArgTask


class ListArgTests(unittest.TestCase):
    def test_registered_as_extra(self):
        self.assertIs(EXTRA_FAMILIES["listarg"], ListArgTask)
        self.assertNotIn("listarg", FAMILIES)

    def test_oracle_solves_every_schema(self):
        for cfg in ("recommended", "recommended-list_shape_repair", "minimal"):
            for seed in range(4):
                self.assertTrue(run_episode(ListArgTask, seed, config_by_name(cfg), "oracle")["success"], (cfg, seed))

    def test_comma_string_is_wrapped_without_the_repair(self):
        on = [run_episode(ListArgTask, s, config_by_name("recommended"), "mid") for s in range(24)]
        off = [run_episode(ListArgTask, s, config_by_name("recommended-list_shape_repair"), "mid") for s in range(24)]
        self.assertEqual(sum(r["task"]["silent_wrong"] for r in on), 0)
        self.assertGreater(sum(r["task"]["silent_wrong"] for r in off), 0)

    def test_target_family_always_joins_the_gate(self):
        fams, notes = gate.families_for("recommended", "recommended-list_shape_repair",
                                        mp={"list_shape_repair": {"outcome": {}, "changed": {}, "touched": {}}})
        self.assertIn("listarg", fams)
        self.assertIn("running listarg, built for it", notes[0])
        targets = gate.target_families()
        for flag, fam in (("job_poll_notes", "jobwait"), ("result_shape_drift", "shapedrift"),
                          ("empty_result_value_hints", "emptyfilter"), ("result_fit_structure", "overcap")):
            self.assertIn(fam, targets[flag])


if __name__ == "__main__":
    unittest.main()
