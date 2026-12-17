"""Self-verification metrics (each done claim graded when made) and exit reasons."""
import unittest

from evals.report import analyze, exit_reason, markdown, self_verification
from evals.runner import claim_metrics, run_episode
from evals.suite import FAMILIES, config_by_name


class ClaimMetricTests(unittest.TestCase):
    def test_no_claims(self):
        self.assertEqual(claim_metrics([], False), {"n": 0})

    def test_false_claim_caught_then_repaired(self):
        m = claim_metrics([(False, False), (True, True)], True)
        self.assertEqual((m["n"], m["false"], m["false_caught"], m["false_passed"]), (2, 1, 1, 0))
        self.assertTrue(m["repaired"])
        self.assertEqual(m["right_rejected"], 0)

    def test_false_claim_let_through(self):
        m = claim_metrics([(False, True)], False)
        self.assertEqual(m["false_passed"], 1)
        self.assertFalse(m["repaired"])

    def test_right_claim_rejected_and_unknown_grade(self):
        m = claim_metrics([(True, False), (None, True)], True)
        self.assertEqual((m["right_rejected"], m["false"]), (1, 0))

    def test_episode_records_claims(self):
        r = run_episode(FAMILIES["bugfix"], 1, config_by_name("-verify_before_finish"), "oracle")
        self.assertTrue(r["success"], r["error"])
        self.assertEqual(r["claims"]["first_correct"], True)
        self.assertEqual(r["claims"]["false"], 0)


class ExitReasonTests(unittest.TestCase):
    def test_reasons(self):
        cases = [({"error": None, "success": True}, "solved"),
                 ({"error": None, "success": False}, "finished wrong"),
                 ({"error": "step budget exhausted"}, "out of steps"),
                 ({"error": "model error: 529"}, "model error"),
                 ({"error": "context overflow: 1 > 0"}, "context overflow"),
                 ({"error": "HARNESS BUG: Traceback"}, "harness bug"),
                 ({"error": "crashed out of budget"}, "crashed")]
        for ep, want in cases:
            self.assertEqual(exit_reason(ep), want, ep)


class AggregateTests(unittest.TestCase):
    def eps(self):
        base = {"family": "f", "seed": 0, "repeat": 0, "profile": "mid", "cost": 0.0, "input_tokens": 0,
                "output_tokens": 0, "steps": 1, "sim_time": 0.0, "cache_read": 0, "error": None, "task": {}}
        return [
            {**base, "config": "full", "success": True, "finished": True,
             "claims": claim_metrics([(False, False), (True, True)], True)},
            {**base, "seed": 1, "config": "full", "success": False, "finished": True,
             "claims": claim_metrics([(False, True)], False)},
        ]

    def test_rates(self):
        v = self_verification(self.eps())["full"]["mid"]
        self.assertEqual(v["detection"], 0.5)
        self.assertEqual(v["false_rejection"], 0.0)
        self.assertEqual(v["repair"], 0.5)
        self.assertEqual((v["claimed"], v["verified"]), (2, 1))

    def test_report_renders_sections(self):
        text = markdown(analyze(self.eps()))
        self.assertIn("Self-verification", text)
        self.assertIn("Why runs ended", text)


if __name__ == "__main__":
    unittest.main()
