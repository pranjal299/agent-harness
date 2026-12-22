"""emptyfilter (evals round 43): a filter value spelled unlike the service's data returns an empty list."""
import unittest

from evals.runner import run_episode
from evals.suite import EXTRA_FAMILIES, FAMILIES, config_by_name
from evals.tasks.emptyfilter import VARIANTS, EmptyFilterTask


class EmptyFilterTests(unittest.TestCase):
    def test_registered_as_extra(self):
        self.assertIs(EXTRA_FAMILIES["emptyfilter"], EmptyFilterTask)
        self.assertNotIn("emptyfilter", FAMILIES)

    def test_true_count_is_positive_and_user_wording_finds_nothing(self):
        for seed in range(len(VARIANTS)):
            t = EmptyFilterTask(seed)
            self.assertGreater(t.count, 0)
            self.assertFalse(any(r[t.field] == t.said for r in t.rows))

    def test_oracle_solves_with_and_without_hints(self):
        for cfg in ("recommended", "recommended-empty_result_value_hints"):
            for seed in range(len(VARIANTS)):
                self.assertTrue(run_episode(EmptyFilterTask, seed, config_by_name(cfg), "oracle")["success"], (cfg, seed))

    def test_zero_is_wrong(self):
        t = EmptyFilterTask(0)
        t.state["submitted"] = ["0"]
        self.assertFalse(t.check(None, None))


if __name__ == "__main__":
    unittest.main()
