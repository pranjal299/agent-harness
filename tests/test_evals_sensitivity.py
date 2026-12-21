"""Flag sensitivity map and the gate's flag-aware family choice (evals round 12)."""
import unittest

from evals import gate, sensitivity as S


def ep(cfg, fam="bugfix", seed=0, prof="mid", success=True, steps=5, cost=0.10, stats=None, **kw):
    d = {"config": cfg, "family": fam, "seed": seed, "profile": prof, "repeat": 0, "success": success,
         "finished": True, "steps": steps, "input_tokens": 100, "output_tokens": 10, "cache_read": 0,
         "cost": cost, "stats": stats or {}}
    d.update(kw)
    return d


class CompareTests(unittest.TestCase):
    def test_same_touched_changed(self):
        self.assertEqual(S.compare(ep("a"), ep("b")), "same")
        self.assertEqual(S.compare(ep("a"), ep("b", stats={"edit_undos": 1})), "touched")
        self.assertEqual(S.compare(ep("a"), ep("b", steps=6)), "outcome")
        self.assertEqual(S.compare(ep("a"), ep("b", success=False)), "outcome")
        self.assertEqual(S.compare(ep("a"), ep("b", input_tokens=140, cost=0.11)), "tokens")

    def test_timings_are_not_behaviour(self):
        self.assertEqual(S.compare(ep("a", stats={"tool_latency_s": 1.0}), ep("b", stats={"tool_latency_s": 2.0})),
                         "same")
        self.assertEqual(S.compare(ep("a", stats={"edit_undo_snapshot_ms": 3}), ep("b", stats={"edit_undo_snapshot_ms": 9})),
                         "same")

    def test_cost_rounding_ignores_float_noise(self):
        self.assertEqual(S.compare(ep("a", cost=0.1), ep("b", cost=0.1 + 1e-12)), "same")


class MapTests(unittest.TestCase):
    def eps(self):
        out = []
        for fam in ("bugfix", "catalog"):
            for seed in (0, 1):
                out.append(ep("recommended", fam, seed))
                # x moves bugfix only; y only touches counters; z does nothing
                out.append(ep("recommended-x", fam, seed, success=(fam != "bugfix" or seed == 1),
                              cost=0.12 if fam == "bugfix" else 0.10))
                out.append(ep("recommended-y", fam, seed, stats={"y_runs": 1}))
                out.append(ep("recommended+z", fam, seed))
                out.append(ep("recommended-t", fam, seed, input_tokens=120))  # schema tokens only
        return out

    def test_build_map_and_summary(self):
        mp = S.build_map(self.eps())
        self.assertEqual(mp["x"]["changed"], {"bugfix": 2})
        self.assertEqual(mp["x"]["outcome"], {"bugfix": 1})  # seed 0 fails; seed 1 only costs more
        self.assertEqual(mp["x"]["tokens"], {"bugfix": 1})
        self.assertEqual(mp["t"]["outcome"], {})
        self.assertEqual(mp["t"]["changed"], {"bugfix": 2, "catalog": 2})
        self.assertEqual(mp["x"]["success"], {"bugfix": -0.5})
        self.assertAlmostEqual(mp["x"]["cost"]["bugfix"], 0.2)
        self.assertEqual(mp["y"]["touched"], {"bugfix": 2, "catalog": 2})
        self.assertEqual(mp["z"]["direction"], "+")
        self.assertEqual(S.summary(mp), {"changed": ["t", "x"], "outcome": ["x"], "tokens_only": ["t"],
                                         "touched_only": ["y"], "blind": ["z"]})

    def test_unpaired_episodes_are_skipped(self):
        mp = S.build_map([ep("recommended-x", "bugfix", 5)])
        self.assertEqual(mp, {})

    def test_markdown_lists_blind_flags(self):
        mp = S.build_map(self.eps())
        md = S.markdown(mp, {"base": "recommended", "episodes": 16, "families": ["bugfix", "catalog"],
                             "profiles": ["mid"], "seeds": [0, 1], "bench": {"z": ["harness/tools/bench/z.py"]}})
        self.assertIn("| x | - | bugfix (1) | 1 |", md)
        self.assertIn("- z: harness/tools/bench/z.py", md)

    def test_flips_follow_the_base(self):
        names = S.flips("recommended", ["compaction", "status_footer"])
        self.assertEqual(names, ["recommended-compaction", "recommended+status_footer"])

    def test_bench_for_finds_a_tools_bench(self):
        self.assertTrue(any("edit_undo" in b for b in S.bench_for("edit_undo")))
        self.assertIn("evals/compaction_probe.py", S.bench_for("compaction_rehydrate"))
        self.assertEqual(S.bench_for("no_such_flag_xyz"), [])


class GateFamilyTests(unittest.TestCase):
    MP = {"compaction": {"outcome": {"needle": 4, "rulekeep": 9, "catalog": 1}, "touched": {},
                         "changed": {"needle": 4, "rulekeep": 9, "catalog": 1, "stale": 6}},
          "tool_examples": {"outcome": {}, "changed": {"bugfix": 6, "stale": 6}, "touched": {}},
          "concise_default": {"outcome": {}, "changed": {"tools_long_output": 6}, "touched": {}},
          "edit_undo": {"changed": {}, "touched": {"bugfix": 3}},
          "status_footer": {"changed": {}, "touched": {}}}

    def test_changed_flags(self):
        self.assertEqual(gate.changed_flags("recommended", "recommended-compaction"), ["compaction"])
        self.assertEqual(gate.changed_flags("recommended", "recommended"), [])

    def test_adds_families_the_flag_moves(self):
        fams, notes = gate.families_for("recommended", "recommended-compaction", mp=self.MP)
        self.assertEqual(fams[:len(gate.DEFAULT_FAMILIES)], list(gate.DEFAULT_FAMILIES))
        self.assertEqual(fams[len(gate.DEFAULT_FAMILIES):], ["rulekeep", "catalog"])  # needle already pinned
        self.assertEqual(notes, [])

    def test_cap_on_extra_families(self):
        fams, _ = gate.families_for("recommended", "recommended-compaction", mp=self.MP, max_extra=1)
        self.assertEqual(fams[-1], "rulekeep")
        self.assertEqual(len(fams), len(gate.DEFAULT_FAMILIES) + 1)

    def test_notes_for_flags_the_suite_cannot_see(self):
        fams, notes = gate.families_for("recommended", "recommended-edit_undo", mp=self.MP)
        self.assertEqual(fams, list(gate.DEFAULT_FAMILIES))
        self.assertEqual(len(notes), 1)
        self.assertIn("edit_undo: only touches harness counters", notes[0])
        self.assertIn("edit_undo.py", notes[0])
        fams, notes = gate.families_for("recommended", "recommended-tool_examples", mp=self.MP)
        self.assertEqual(fams, list(gate.DEFAULT_FAMILIES))  # token-only changes pull in no families
        self.assertIn("only tokens or cost on 2 families", notes[0])
        fams, notes = gate.families_for("recommended", "recommended-concise_default", mp=self.MP)
        self.assertEqual(fams[-1], "tools_long_output")  # pinned set can't see its cost, so add the family that can
        self.assertIn("only tokens or cost on 1 family", notes[0])
        _, notes = gate.families_for("recommended", "recommended+status_footer", mp=self.MP)
        self.assertIn("changes nothing", notes[0])

    def test_flag_missing_from_map(self):
        _, notes = gate.families_for("recommended", "recommended-repo_map", mp=self.MP)
        self.assertIn("not in the sensitivity map", notes[0])


class CostLooTests(unittest.TestCase):
    def test_kinds(self):
        mp = {
            "a": {"direction": "-", "outcome": {}, "cost": {"x": -0.04, "y": -0.02}, "success": {}},
            "b": {"direction": "-", "outcome": {"x": 2}, "cost": {"x": -0.10}, "success": {"x": -0.5}},
            "c": {"direction": "-", "outcome": {"x": 1}, "cost": {}, "success": {"x": 0.17}},
            "d": {"direction": "-", "outcome": {}, "cost": {"y": 0.05}, "success": {}},
            "e": {"direction": "-", "outcome": {}, "cost": {}, "success": {}},
            "f": {"direction": "+", "outcome": {}, "cost": {"x": 0.5}, "success": {}},
        }
        rows = {r["flag"]: r for r in S.cost_loo(mp, ["x", "y"])}
        self.assertNotIn("f", rows)  # off in the base: not a default-on flag
        self.assertEqual(rows["a"]["kind"], "adds cost, no outcome change")
        self.assertAlmostEqual(rows["a"]["on_cost"], 0.03)
        self.assertEqual(rows["b"]["kind"], "changes an outcome")
        self.assertEqual(rows["c"]["kind"], "success only rises when off")
        self.assertEqual(rows["d"]["kind"], "saves cost, no outcome change")
        self.assertEqual(rows["e"]["kind"], "no change")
        md = S.cost_loo_markdown(list(rows.values()), {"base": "recommended", "episodes": 10, "bench": {"a": ["b.py"]}})
        self.assertIn("| a | +3.0% | none | b.py |", md)
        self.assertIn("| c | +0.0% | x (+17.0%) | suite |", md)


if __name__ == "__main__":
    unittest.main()


class NeedleNotesBlockTests(unittest.TestCase):
    """Needle oracle after compaction (lead's round 10 pick for ws/evals)."""

    class FakeView:
        def __init__(self, text, noticed=True):
            self.text, self.noticed = text, noticed

        def sees(self, s):
            return self.noticed and s in self.text

    def test_reads_the_block(self):
        from evals.tasks.needle import NeedleTask
        v = self.FakeView("Summary.\n\nYour notes:\n- svc_0 checksum=K-1\n- svc_1 checksum=K-2\n\n\nFiles already read")
        self.assertEqual(NeedleTask._notes_block(v), {"svc_0 checksum=K-1", "svc_1 checksum=K-2"})

    def test_missed_block_or_no_block(self):
        from evals.tasks.needle import NeedleTask
        self.assertEqual(NeedleTask._notes_block(self.FakeView("Your notes:\n- a\n", noticed=False)), set())
        self.assertEqual(NeedleTask._notes_block(self.FakeView("no notes here")), set())

    def test_forced_compaction_no_longer_loses_a_noted_run(self):
        # seed 3, weak: passed unforced but failed after a forced 50% compaction under the old oracle
        from evals.ablate import _import_packages
        _import_packages()
        from evals.compaction_probe import forced_compaction
        from evals.runner import run_episode
        from evals.suite import FAMILIES, config_by_name
        cls, cfg = FAMILIES["needle"], config_by_name("recommended")
        ref = run_episode(cls, 3, cfg, "weak")
        rec = {}
        with forced_compaction(max(2, round(0.5 * ref["steps"])), rec, cls.fact_patterns):
            r = run_episode(cls, 3, cfg, "weak")
        self.assertTrue(rec.get("forced"))
        self.assertTrue(ref["success"])
        self.assertTrue(r["success"])


class FamilyCheckTests(unittest.TestCase):
    def eps(self, drop_family="safety", n=12):
        out = []
        for fam in ("bugfix", "needle", "stale", "safety"):
            for seed in range(n):
                for prof in ("weak", "mid", "strong"):
                    out.append(ep("base", fam, seed, prof, success=True))
                    out.append(ep("cand", fam, seed, prof, success=(fam != drop_family)))
        return out

    def test_one_collapsed_family_fails_the_change(self):
        failed, per = gate.family_check(self.eps(), "base", "cand", alpha=0.05, family_margin=0.10)
        self.assertEqual(failed, ["safety"])
        self.assertEqual(per["safety"][0], -1.0)
        d = gate.decide(self.eps(), "base", "cand", margin=0.30, cost_margin=0.15, alpha=0.05)
        self.assertEqual(d["success"], "FAIL")  # pooled -25% sits inside a 30% margin; the family check catches it
        d = gate.decide(self.eps(), "base", "cand", margin=0.30, cost_margin=0.15, alpha=0.05, family_margin=None)
        self.assertNotEqual(d["success"], "FAIL")

    def test_no_change_no_family_fails(self):
        failed, _ = gate.family_check(self.eps(drop_family=None), "base", "cand", alpha=0.05, family_margin=0.10)
        self.assertEqual(failed, [])
