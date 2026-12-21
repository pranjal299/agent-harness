"""Off-target fault arms for the recovery mechanisms (evals/faultarms.py, mcpfaults arms)."""
import unittest

from evals.faultarms import ARMS, TARGETS, analyse, harms, verdicts
from evals.suite import FAMILIES
from evals.tasks.mcpfaults import KINDS, N_FAULTS, MCPFaultsTask, mcpfaults_arm
from evals.userstyle import style_family


class ArmTests(unittest.TestCase):
    def test_arms_pair_with_the_mixed_family(self):
        base = MCPFaultsTask(5)
        for arm in ARMS:
            t = style_family(f"mcpfaults@{arm}")(5)
            self.assertEqual((t.id, t.orders, t.total, t.declares_schema),
                             (base.id, base.orders, base.total, base.declares_schema), arm)
            if arm in KINDS:
                self.assertEqual(sorted(t.faults), sorted(base.faults))
                self.assertEqual(set(t.faults.values()), {arm})
                self.assertEqual(len(t.faults), N_FAULTS)
            else:
                self.assertEqual(t.faults, {})
        self.assertEqual(getattr(mcpfaults_arm("crash"), "crash_at", None) is not None, True)
        self.assertIsNone(getattr(mcpfaults_arm("none"), "crash_at", None))

    def test_unknown_arm_and_families_unchanged(self):
        self.assertIsNone(style_family("mcpfaults@nope"))
        self.assertNotIn("mcpfaults@none", FAMILIES)
        self.assertIs(mcpfaults_arm("empty"), mcpfaults_arm("empty"))

    def test_targets_name_real_arms(self):
        for mech, arms in TARGETS.items():
            self.assertTrue(set(arms) <= set(ARMS), mech)


class AnalysisTests(unittest.TestCase):
    def rec(self, arm, cfg, seed, ok, cost, steps=10):
        return {"family": f"mcpfaults@{arm}", "config": cfg, "seed": seed, "profile": "mid", "success": ok,
                "cost": cost, "steps": steps}

    def test_off_target_harm_fails_only_when_it_holds_on_every_set(self):
        def make(harm_seeds):
            recs = []
            for s in range(8):
                recs += [self.rec("rate_limit", "base", s, True, 1.0, 8), self.rec("rate_limit", "base-tool_transient_retry", s, True, 1.0, 10),
                         self.rec("empty", "base", s, s not in harm_seeds, 1.0),
                         self.rec("empty", "base-tool_transient_retry", s, True, 1.0)]
            return analyse(recs, "base")
        bad, mild = make(range(8)), make({0})
        self.assertEqual(harms(bad["tool_transient_retry"]["empty"]), ["success"])
        v = verdicts([bad, bad])["tool_transient_retry"]
        self.assertEqual(v["verdict"], "FAIL")
        self.assertEqual(v["off_target_harm"], {"empty": ["success"]})
        self.assertEqual(v["target_gain"], ["rate_limit"])  # fewer steps on its own fault
        self.assertEqual(verdicts([bad, mild])["tool_transient_retry"]["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
