"""shapedrift (evals round 44): an outside tool's result shape changes between two calls."""
import json
import unittest

from evals.runner import run_episode
from evals.suite import EXTRA_FAMILIES, FAMILIES, config_by_name
from evals.tasks.shapedrift import ShapeDriftTask


class ShapeDriftTests(unittest.TestCase):
    def test_registered_as_extra(self):
        self.assertIs(EXTRA_FAMILIES["shapedrift"], ShapeDriftTask)
        self.assertNotIn("shapedrift", FAMILIES)

    def test_second_product_drifts(self):
        for seed, old, new in ((0, "price", "price_cents"), (1, "amount", "amount")):
            t = ShapeDriftTask(seed)
            a, b = t._offers(t.skus[0], False)[0], t._offers(t.skus[1], True)[0]
            self.assertIn(old, a)
            self.assertIn(new, b)
            self.assertIsInstance(b[new], int)

    def test_oracle_solves_both_ways(self):
        for cfg in ("recommended", "recommended-result_shape_drift"):
            for seed in range(4):
                self.assertTrue(run_episode(ShapeDriftTask, seed, config_by_name(cfg), "oracle")["success"], (cfg, seed))

    def test_unit_error_is_wrong(self):
        t = ShapeDriftTask(0)
        t.state["submitted"] = [f"{t.cents[t.skus[0]][0] / 100 + t.cents[t.skus[1]][0]:.2f}"]
        self.assertFalse(t.check(None, None))
        self.assertTrue(t.metrics(None)["unit_error"])


if __name__ == "__main__":
    unittest.main()
