"""Model / harness / interaction / task variance split, and cost and time in the headline."""
import unittest

from evals.report import analyze, config_table, markdown, variance_breakdown


def ep(config, profile, seed, success, cost=0.1, t=10.0):
    return {"family": "f", "seed": seed, "repeat": 0, "profile": profile, "config": config, "success": success,
            "finished": True, "cost": cost, "sim_time": t, "input_tokens": 0, "output_tokens": 0, "steps": 1,
            "cache_read": 0, "cache_ratio": 0.0, "error": None, "task": {}}


def grid(fn):
    return [ep(c, p, s, fn(c, p, s)) for c in ("full", "-x") for p in ("weak", "strong") for s in range(8)]


class VarianceTests(unittest.TestCase):
    def test_model_only(self):
        v = variance_breakdown(grid(lambda c, p, s: p == "strong"))
        self.assertAlmostEqual(v["model"], 1.0)
        self.assertAlmostEqual(v["harness"], 0.0)

    def test_harness_only(self):
        v = variance_breakdown(grid(lambda c, p, s: c == "full"))
        self.assertAlmostEqual(v["harness"], 1.0)
        self.assertEqual(v["harness_range"], [0.0, 1.0])

    def test_interaction_only(self):
        v = variance_breakdown(grid(lambda c, p, s: (c == "full") == (p == "strong")))
        self.assertAlmostEqual(v["interaction"], 1.0)
        self.assertAlmostEqual(v["model"] + v["harness"], 0.0)

    def test_task_only_and_shares_sum_to_one(self):
        v = variance_breakdown(grid(lambda c, p, s: s % 2 == 0))
        self.assertAlmostEqual(v["task"], 1.0)
        mixed = variance_breakdown(grid(lambda c, p, s: (s * 7 + len(c) + len(p)) % 3 == 0))
        total = sum(mixed[k] for k in ("model", "harness", "interaction", "task", "residual"))
        self.assertAlmostEqual(total, 1.0)

    def test_unbalanced_cells_use_common_instances(self):
        eps = grid(lambda c, p, s: p == "strong") + [ep("full", "weak", 99, True)]
        self.assertEqual(variance_breakdown(eps)["instances"], 8)

    def test_needs_two_arms_each_way(self):
        self.assertIsNone(variance_breakdown([ep("full", "weak", 0, True), ep("full", "weak", 1, False)]))

    def test_exclude(self):
        eps = grid(lambda c, p, s: c == "full") + [ep("minimal", p, s, False) for p in ("weak", "strong") for s in range(8)]
        v = variance_breakdown(eps, exclude=lambda c: c == "minimal")
        self.assertEqual(v["configs"], ["-x", "full"])


class HeadlineTests(unittest.TestCase):
    def test_time_in_config_table_and_headline(self):
        eps = grid(lambda c, p, s: c == "full")
        t = config_table(eps)["full"]["weak"]
        self.assertEqual(t["mean_time"], 10.0)
        text = markdown(analyze(eps))
        self.assertIn("How much is model, how much is harness", text)
        self.assertIn("· 10s", text)
        self.assertIn("| flag | verdict | cost | time | why |", text)


if __name__ == "__main__":
    unittest.main()
