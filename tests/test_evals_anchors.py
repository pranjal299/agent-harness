"""Suite acceptance anchors (evals/anchors.py). Round 29."""
import unittest

from evals.anchors import band, harness_anchor, model_anchor, report, shuffled_control


def rec(fam, cfg, prof, seed, ok):
    return {"family": fam, "config": cfg, "profile": prof, "seed": seed, "success": ok}


class AnchorTests(unittest.TestCase):
    def test_band_labels(self):
        recs = [rec("a", c, p, s, True) for c in ("x", "y") for p in ("weak", "strong") for s in range(5)]
        recs += [rec("b", c, p, s, False) for c in ("x", "y") for p in ("weak", "strong") for s in range(5)]
        recs += [rec("c", c, p, s, c == "y") for c in ("x", "y") for p in ("weak", "strong") for s in range(5)]
        b = band(recs)
        self.assertEqual((b["a"]["label"], b["b"]["label"], b["c"]["label"]),
                         ("saturated_everywhere", "floor_everywhere", "ok"))

    def test_model_and_harness_anchors_flag_only_clear_inversions(self):
        recs = []
        for s in range(30):
            recs += [rec("f", "recommended", "weak", s, True), rec("f", "recommended", "strong", s, s % 3 == 0),
                     rec("f", "minimal+retry_backoff", "weak", s, False), rec("f", "minimal+retry_backoff", "strong", s, s % 2 == 0)]
        m = model_anchor(recs)
        self.assertEqual([(x["family"], x["config"]) for x in m], [("f", "recommended")])
        self.assertEqual(harness_anchor(recs), [])  # preset beats bare for weak; strong: 33% vs 50% is not significant
        recs2 = [rec("g", "recommended", "mid", s, False) for s in range(30)] + \
                [rec("g", "minimal+retry_backoff", "mid", s, True) for s in range(30)]
        self.assertEqual([x["family"] for x in harness_anchor(recs2)], ["g"])

    def test_shuffled_control_reads_audit_rows(self):
        rows = [{"family": "a", "seed": 0, "verdicts": {"other_instance": False}},
                {"family": "b", "seed": 0, "verdicts": {"other_instance": True}},
                {"family": "c", "seed": 0, "verdicts": {"other_instance": "n/a: none"}}]
        self.assertEqual(shuffled_control(rows), {"judged": 2, "passed": ["b/0"], "not_applicable": 1})
        md, flags = report([rec("a", "x", "weak", 0, True)], rows)
        self.assertIn("1 passed: b/0", md)


if __name__ == "__main__":
    unittest.main()
