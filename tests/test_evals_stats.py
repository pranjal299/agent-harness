import unittest

from evals.stats import cluster_bootstrap, pass_at_k, pass_hat_k, paired_delta, percentile, wilson


class StatsTests(unittest.TestCase):
    def test_wilson_bounds(self):
        lo, hi = wilson(5, 10)
        self.assertLess(lo, 0.5)
        self.assertGreater(hi, 0.5)
        self.assertEqual(wilson(0, 0), (0.0, 1.0))
        self.assertEqual(wilson(10, 10)[1], 1.0)

    def test_pass_k(self):
        self.assertAlmostEqual(pass_at_k(10, 5, 1), 0.5)
        self.assertAlmostEqual(pass_hat_k(10, 5, 1), 0.5)
        self.assertEqual(pass_hat_k(4, 3, 4), 0.0)
        self.assertEqual(pass_hat_k(4, 4, 4), 1.0)
        self.assertAlmostEqual(pass_hat_k(4, 3, 2), 3 / 6)
        self.assertEqual(pass_at_k(4, 3, 2), 1.0)

    def test_cluster_bootstrap_degenerate(self):
        p, lo, hi = cluster_bootstrap({"a": [1.0, 1.0], "b": [1.0]})
        self.assertEqual((p, lo, hi), (1.0, 1.0, 1.0))

    def test_paired_delta_detects_consistent_gain(self):
        base = [(f"t{i}", 0, 0.0) for i in range(30)]
        better = [(f"t{i}", 0, 1.0 if i % 10 else 0.0) for i in range(30)]
        d = paired_delta(better, base)
        self.assertTrue(d["significant"])
        self.assertGreater(d["lo"], 0)
        self.assertEqual(d["pairs"], 30)

    def test_paired_delta_null(self):
        a = [(f"t{i}", 0, float(i % 2)) for i in range(20)]
        d = paired_delta(a, a)
        self.assertEqual(d["delta"], 0.0)
        self.assertFalse(d["significant"])

    def test_paired_delta_drops_unmatched(self):
        d = paired_delta([("x", 0, 1.0), ("y", 0, 1.0)], [("x", 0, 0.0)])
        self.assertEqual(d["pairs"], 1)

    def test_percentile(self):
        self.assertEqual(percentile([1, 2, 3, 4, 5], 0.5), 3)
        self.assertEqual(percentile([], 0.5), 0.0)


if __name__ == "__main__":
    unittest.main()
