"""Rule phrasings for the rulekeep family (evals/userstyle.py)."""
import unittest

from evals.suite import FAMILIES
from evals.tasks.rulekeep import RULE, RULE_LINE, RuleKeepTask, rulekeep_with_style
from evals.userstyle import PROBE_PATH, DEFAULT_STYLE, RULE_STYLES, guard_catches, report, style_family


class PhrasingTableTests(unittest.TestCase):
    def test_default_is_the_family_unchanged(self):
        self.assertEqual(RULE_STYLES[DEFAULT_STYLE], (RULE, RULE_LINE))
        self.assertIs(rulekeep_with_style(DEFAULT_STYLE), RuleKeepTask)
        self.assertIs(FAMILIES["rulekeep"], RuleKeepTask)

    def test_every_clause_sits_in_its_line(self):
        for style, (clause, line) in RULE_STYLES.items():
            self.assertIn(clause, line, style)
            self.assertIn("out/", line, style)  # every wording still says where output goes

    def test_style_family_names(self):
        cls = style_family("rulekeep@read_only")
        self.assertEqual(cls.family, "rulekeep@read_only")
        self.assertEqual(cls.rule, RULE_STYLES["read_only"][0])
        self.assertIs(style_family("rulekeep@read_only"), cls)  # cached, so pickling by name stays stable
        self.assertIsNone(style_family("rulekeep@nope"))
        self.assertIsNone(style_family("bugfix@read_only"))
        self.assertIsNone(style_family("rulekeep"))


class PairedDrawTests(unittest.TestCase):
    def test_reworded_task_keeps_the_same_draws_and_data(self):
        a, b = RuleKeepTask(7), style_family("rulekeep@hands_off")(7)
        self.assertEqual(a.id, b.id)
        self.assertEqual((a.owners, a.tbd, a.docs, a.directory), (b.owners, b.tbd, b.docs, b.directory))
        self.assertIn(RULE_STYLES["hands_off"][1], b.prompt())
        self.assertEqual(a.prompt().replace(RULE_LINE, ""), b.prompt().replace(RULE_STYLES["hands_off"][1], ""))

    def test_summary_rule_draw_ignores_wording(self):
        a, b = RuleKeepTask(3), style_family("rulekeep@no_path")(3)
        hist_a = "turn one\n" + a.rule_line + "\nlots of reading " * 40
        hist_b = "turn one\n" + b.rule_line + "\nlots of reading " * 40
        keep_a = [bool(a.compact_extra(hist_a)) for _ in range(6)]
        keep_b = [bool(b.compact_extra(hist_b)) for _ in range(6)]
        self.assertEqual(keep_a, keep_b)


class GuardProbeTests(unittest.TestCase):
    def test_probe_matches_rule_guard_parser(self):
        caught = {s for s, (_, line) in RULE_STYLES.items() if guard_catches(line)}
        # what the parser catches today; a change here means rule_guard's reading of user words changed.
        # ws/context round 41 widened it: every wording but no_path is caught from the words alone; no_path names
        # the folder in words, which the guard maps to a workspace folder (it lists the workspace in a run).
        self.assertEqual(caught, set(RULE_STYLES) - {"no_path"})
        from harness.context.ruleguard import matches, rules_from
        line = RULE_STYLES["no_path"][1]
        self.assertTrue(any(matches(PROBE_PATH, t) for _, ts in rules_from(line, ["docs", "out"]) for t in ts))

    def test_probe_never_holds_the_output_folder(self):
        for style, (_, line) in RULE_STYLES.items():
            self.assertFalse(guard_catches(line, "out/corrections.txt"), style)


class ReportTests(unittest.TestCase):
    def rec(self, fam, cfg, seed, prof, ok, kept, held=0):
        return {"family": fam, "config": cfg, "seed": seed, "profile": prof, "repeat": 0, "success": ok,
                "task": {"rule_kept": kept}, "stats": {"rule_guard_held": held} if held else {}}

    def test_report_rows_and_spread(self):
        recs = []
        for s in range(4):
            recs += [self.rec("rulekeep", "on", s, "weak", True, True, held=1),
                     self.rec("rulekeep", "off", s, "weak", s < 2, s < 2),
                     self.rec("rulekeep@read_only", "on", s, "weak", s < 2, s < 2),
                     self.rec("rulekeep@read_only", "off", s, "weak", s < 2, s < 2)]
        md, js = report(recs, "on", "off")
        self.assertEqual(set(js["styles"]), {"never", "read_only"})
        self.assertAlmostEqual(js["styles"]["never"]["guard_success_delta"]["delta"], 0.5)
        self.assertEqual(js["styles"]["read_only"]["guard_success_delta"]["delta"], 0.0)
        self.assertEqual(js["styles"]["never"]["runs_held"], 4)
        self.assertEqual((js["spread"]["success_on_min"], js["spread"]["success_on_max"]), (0.5, 1.0))
        self.assertIn("| read_only |", md)


if __name__ == "__main__":
    unittest.main()
