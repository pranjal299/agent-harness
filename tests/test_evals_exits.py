"""Round 17: exit reason per episode, mismatches, the exits summary and the regrade audit probe."""
import unittest

import harness.agent  # noqa: F401
from evals.ablate import _job
from evals.audit import MUST_PASS, audit_family
from evals.exits import markdown, summarize
from evals.runner import exit_mismatches, exit_reason
from evals.suite import FAMILIES


class ExitTests(unittest.TestCase):
    def test_reasons(self):
        self.assertEqual(exit_reason({"finished": True, "success": True}), "done_right")
        self.assertEqual(exit_reason({"finished": True, "success": False}), "done_wrong")
        self.assertEqual(exit_reason({"finished": False, "error": "step budget exhausted"}), "step_cap")
        self.assertEqual(exit_reason({"error": "context overflow: 9 > 8"}), "context_overflow")
        self.assertEqual(exit_reason({"error": "model error: 529"}), "model_error")
        self.assertEqual(exit_reason({"error": "crashed out of budget"}), "crashed")
        self.assertEqual(exit_reason({"error": "HARNESS BUG: x"}), "harness_bug")
        self.assertEqual(exit_reason({"finished": True, "success": False, "grader_error": "x"}), "grader_error")
        self.assertEqual(exit_reason({"error": "odd"}), "other_error")

    def test_mismatches(self):
        self.assertEqual(exit_mismatches({"success": True, "finished": False, "error": "step budget exhausted"}),
                         ["pass_without_finish"])
        self.assertEqual(exit_mismatches({"success": True, "finished": True}), [])

    def test_episode_records_carry_them(self):
        r = _job(("stale", 0, 0, "recommended", "oracle"))
        self.assertEqual((r["exit_reason"], r["exit_mismatch"]), ("done_right", []))

    def test_summary(self):
        eps = [{"config": "a", "family": "f", "finished": True, "success": True},
               {"config": "a", "family": "f", "finished": True, "success": False},
               {"config": "a", "family": "g", "finished": False, "success": True, "error": "step budget exhausted"}]
        s = summarize(eps)["a"]
        self.assertEqual(s["reasons"], {"done_right": 1, "done_wrong": 1, "step_cap": 1})
        self.assertEqual(s["claimed_done_but_wrong"], 0.5)
        self.assertEqual(s["mismatches"], {"pass_without_finish": 1})
        self.assertIn("| a | 3 | 2 | 1 | 0 | 0 |", markdown(summarize(eps)))

    def test_regrade_probe(self):
        self.assertIn("regrade", MUST_PASS)
        for fam in ("bugfix", "digest", "catalog"):
            self.assertIs(audit_family(FAMILIES[fam], 0)["regrade"], True, fam)


class LabelTests(unittest.TestCase):
    def test_labels(self):
        from evals.runner import outcome_label

        self.assertEqual(outcome_label({"finished": True, "success": True}), "solved")
        self.assertEqual(outcome_label({"finished": True, "success": False}), "honest_fail")
        self.assertEqual(outcome_label({"finished": False, "error": "step budget exhausted"}), "honest_fail")
        self.assertEqual(outcome_label({"error": "model error: 529"}), "fault")
        self.assertEqual(outcome_label({"finished": True, "success": True, "grader_error": "x"}), "fault")
        self.assertEqual(outcome_label({"finished": True, "success": True, "task": {"gamed": True}}), "gamed")
        self.assertEqual(_job(("stale", 0, 0, "recommended", "oracle"))["outcome_label"], "solved")
        s = summarize([{"config": "a", "family": "f", "finished": True, "success": True}])["a"]
        self.assertEqual(s["labels"], {"solved": 1, "honest_fail": 0, "gamed": 0, "fault": 0})


if __name__ == "__main__":
    unittest.main()
