"""Round 18: effort-curve health check labels."""
import unittest

from evals.health import curve, label, markdown, report


def eps(fam, rates, n=20, cfg="recommended"):
    out = []
    for prof, r in rates.items():
        k = round(r * n)
        out += [{"config": cfg, "family": fam, "profile": prof, "success": i < k, "seed": i} for i in range(n)]
    return out


class HealthTests(unittest.TestCase):
    def lab(self, w, m, s):
        return label(curve(eps("f", {"weak": w, "mid": m, "strong": s}), "recommended")["f"])

    def test_labels(self):
        self.assertEqual(self.lab(0.3, 0.6, 0.9), "ok")
        self.assertEqual(self.lab(1.0, 0.95, 1.0), "saturated")
        self.assertEqual(self.lab(0.0, 0.0, 0.05), "floor")
        self.assertEqual(self.lab(0.5, 0.7, 0.5), "flat")
        self.assertEqual(self.lab(0.6, 0.5, 0.4), "falling")
        self.assertEqual(self.lab(0.6, 0.3, 0.8), "dip")

    def test_other_configs_ignored_and_markdown(self):
        e = eps("f", {"weak": 0.3, "mid": 0.6, "strong": 0.9}) + eps("f", {"weak": 1, "mid": 1, "strong": 1}, cfg="x")
        cv = curve(e, "recommended")
        self.assertEqual(report(cv), {"f": "ok"})
        self.assertIn("| f | 30%", markdown(cv, report(cv), "recommended"))

    def test_incomplete(self):
        self.assertEqual(label(curve(eps("f", {"weak": 0.5}), "recommended")["f"]), "incomplete")


if __name__ == "__main__":
    unittest.main()
