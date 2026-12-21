"""Three-valued regression gate, driven by a synthetic runner (no simulator)."""
import random
import unittest

from evals.gate import decide, run_gate

FAMS = ("a", "b", "c", "d")
PROFS = ("weak", "strong")


def fake_runner(p_base, p_cand, cost_base=1.0, cost_cand=1.0, seed=0):
    rng = random.Random(seed)

    def run(jobs):
        out = []
        for fam, s, rep, cfg, prof in jobs:
            cand = cfg == "cand"
            p = p_cand if cand else p_base
            # same instance difficulty for both arms, so pairs are correlated like real tasks
            u = random.Random(f"{fam}|{s}|{prof}").random()
            noise = rng.random() * 0.1 - 0.05  # independent per arm
            out.append({"family": fam, "seed": s, "repeat": rep, "profile": prof, "config": cfg,
                        "success": (u + noise) < p,
                        "cost": (cost_cand if cand else cost_base) * (0.9 + 0.2 * rng.random())})
        return out
    return run


class GateTests(unittest.TestCase):
    def gate(self, runner, **kw):
        kw.setdefault("batch_seeds", 3)
        return run_gate("base", "cand", FAMS, PROFS, runner=runner, **kw)

    def test_no_change_passes_but_not_on_the_first_look(self):
        r = self.gate(fake_runner(0.7, 0.7))
        self.assertEqual(r["verdict"], "PASS")
        self.assertGreaterEqual(r["look"], 2)

    def test_big_regression_fails_early(self):
        r = self.gate(fake_runner(0.9, 0.2))
        self.assertEqual(r["verdict"], "FAIL")
        self.assertEqual(r["success"], "FAIL")
        self.assertLess(r["episodes"], r["max_episodes"])

    def test_cost_regression_fails_even_with_equal_success(self):
        r = self.gate(fake_runner(0.7, 0.7, cost_cand=1.6))
        self.assertEqual(r["verdict"], "FAIL")
        self.assertEqual(r["cost"], "FAIL")

    def test_effect_at_the_margin_is_inconclusive(self):
        r = self.gate(fake_runner(0.7, 0.65), max_looks=3, batch_seeds=2)
        self.assertEqual(r["verdict"], "INCONCLUSIVE")
        self.assertEqual(r["episodes"], r["max_episodes"])

    def test_decide_needs_both_metrics_to_pass(self):
        eps = fake_runner(0.7, 0.7, cost_cand=1.1)([(f, s, 0, c, p) for s in range(30) for f in FAMS
                                                  for p in PROFS for c in ("base", "cand")])
        d = decide(eps, "base", "cand", margin=0.05, cost_margin=0.05, alpha=0.05)
        self.assertEqual(d["cost"], "FAIL")
        self.assertEqual(d["verdict"], "FAIL")


class EfficiencyTests(unittest.TestCase):
    def test_steps_and_cost_per_solved(self):
        from evals.gate import _fmt_eff, efficiency

        eps = [{"config": "base", "success": True, "steps": 10, "cost": 0.2},
               {"config": "base", "success": False, "steps": 30, "cost": 0.6},
               {"config": "cand", "success": False, "steps": 5, "cost": 0.1}]
        e = efficiency(eps, "base")
        self.assertEqual((e["solved"], e["steps_per_solved"], e["cost_per_solved"]), (1, 40, 0.8))
        self.assertAlmostEqual(e["failed_steps_share"], 0.75)
        c = efficiency(eps, "cand")
        self.assertIsNone(c["steps_per_solved"])
        self.assertIn("steps 40.0 -> n/a", _fmt_eff({"baseline": e, "candidate": c}))

    def test_gate_reports_efficiency_without_changing_the_verdict(self):
        r = run_gate("base", "cand", FAMS, PROFS, runner=fake_runner(0.7, 0.7), batch_seeds=3)
        self.assertIn("efficiency", r)
        self.assertEqual(set(r["efficiency"]), {"baseline", "candidate"})


if __name__ == "__main__":
    unittest.main()
