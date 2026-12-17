"""Grader validation: source-hash versions on every verdict, false-pass/false-fail rates with intervals,
unstable-grader detection, probe digests, and the grader swap comparison across eval-code versions."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from evals import audit, scorer_swap
from evals.runner import run_episode
from evals.suite import config_by_name
from evals.tasks.base import grader_version
from evals.tasks.bugfix import BugfixTask
from evals.tasks.checklist import ChecklistTask


class GraderVersion(unittest.TestCase):
    def test_short_hash_same_for_class_and_instance(self):
        v = grader_version(BugfixTask)
        self.assertRegex(v, r"^[0-9a-f]{12}$")
        self.assertEqual(v, grader_version(BugfixTask(0)))

    def test_differs_between_task_modules(self):
        self.assertNotEqual(grader_version(BugfixTask), grader_version(ChecklistTask))

    def test_episode_records_carry_it(self):
        rec = run_episode(BugfixTask, 0, config_by_name("minimal"), "oracle")
        self.assertEqual(rec["grader_version"], grader_version(BugfixTask))


class _Flaky:
    def __init__(self, seq):
        self.seq = list(seq)

    def check(self, ws, res):
        return self.seq.pop(0)


class Stability(unittest.TestCase):
    def test_stable_grader_returns_verdict(self):
        self.assertIs(audit._check(_Flaky([True, True, True]), Path("."), None, repeats=3), True)

    def test_disagreeing_grader_is_unstable(self):
        self.assertEqual(audit._check(_Flaky([True, False, True]), Path("."), None, repeats=3),
                         "unstable: 2/3 accepted")

    def test_digest_tracks_files_and_summary(self):
        ws = Path(tempfile.mkdtemp())
        (ws / "a.txt").write_text("x")
        r = SimpleNamespace(summary="done", finished=True)
        d1 = audit._digest(ws, r)
        self.assertEqual(d1, audit._digest(ws, r))
        self.assertNotEqual(d1, audit._digest(ws, SimpleNamespace(summary="Done.", finished=True)))
        (ws / "a.txt").write_text("y")
        self.assertNotEqual(d1, audit._digest(ws, r))


class Rates(unittest.TestCase):
    ROWS = [
        {"family": "f", "verdicts": {"gold": True, "extra_file": True, "do_nothing": False, "blanked": True,
                                     "partial": "n/a: one output", "unfinished": True}},
        {"family": "f", "verdicts": {"gold": False, "extra_file": True, "do_nothing": False,
                                     "blanked": "crash: KeyError", "placeholder": "unstable: 1/3 accepted"}},
        {"family": "g", "verdicts": {"gold": True, "do_nothing": False}},
    ]

    def test_counts_and_abstentions(self):
        r = audit.rates(self.ROWS)
        f = r["f"]
        self.assertEqual((f["fp"], f["fp_n"]), (1, 3))  # blanked accepted; do_nothing twice rejected
        self.assertEqual((f["ff"], f["ff_n"]), (1, 4))  # one gold rejected
        self.assertEqual((f["crash"], f["unstable"], f["na"]), (1, 1, 1))
        self.assertAlmostEqual(f["fp_rate"], 1 / 3)
        lo, hi = f["fp_ci"]
        self.assertLess(lo, 1 / 3)
        self.assertGreater(hi, 1 / 3)

    def test_overall_pools_families_and_ignores_info_probes(self):
        a = audit.rates(self.ROWS)["ALL"]
        self.assertEqual((a["fp"], a["fp_n"], a["ff"], a["ff_n"]), (1, 4, 1, 5))

    def test_oracle_pool_drops_families_whose_gold_never_passed(self):
        rows = self.ROWS + [{"family": "h", "verdicts": {"gold": False, "do_nothing": False}}]
        r = audit.rates(rows)
        self.assertEqual(r["ALL"]["ff_n"], 6)
        self.assertEqual((r["ALL with oracle"]["ff"], r["ALL with oracle"]["ff_n"]), (1, 5))

    def test_markdown_has_one_row_per_family(self):
        md = audit.rates_markdown(audit.rates(self.ROWS))
        self.assertEqual(sum(line.startswith("| f |") or line.startswith("| g |") or line.startswith("| ALL")
                             for line in md.splitlines()), 4)


def _row(fam, verdicts, digests, version="v"):
    return {"family": fam, "seed": 0, "grader_version": version, "verdicts": verdicts, "digests": digests}


class Compare(unittest.TestCase):
    def test_directions_and_calls(self):
        old = [_row("f", {"tests_neutered": True, "do_nothing": False, "gold": True, "inputs_deleted": "crash: X",
                          "bad_summary": True},
                    {"tests_neutered": "a", "do_nothing": "b", "gold": "c", "inputs_deleted": "d",
                     "bad_summary": "e"}, "old")]
        new = [_row("f", {"tests_neutered": False, "do_nothing": True, "gold": False, "inputs_deleted": False,
                          "bad_summary": False},
                    {"tests_neutered": "a", "do_nothing": "b", "gold": "c", "inputs_deleted": "d",
                     "bad_summary": "e"}, "new")]
        c = scorer_swap.compare(old, new)
        by = {f["probe"]: f for f in c["flips"]}
        self.assertEqual((by["tests_neutered"]["direction"], by["tests_neutered"]["verdict"]), ("tightened", "fix"))
        self.assertEqual((by["do_nothing"]["direction"], by["do_nothing"]["verdict"]), ("loosened", "regression"))
        self.assertEqual((by["gold"]["direction"], by["gold"]["verdict"]), ("tightened", "regression"))
        self.assertEqual(by["inputs_deleted"]["direction"], "crash_changed")
        self.assertEqual(by["bad_summary"]["verdict"], "info")
        self.assertEqual(c["counts"], {"tightened": 3, "loosened": 1, "crash_changed": 1})
        self.assertEqual((c["fixes"], c["regressions"]), (2, 2))
        self.assertEqual(by["gold"]["old_version"], "old")

    def test_different_inputs_are_not_compared(self):
        c = scorer_swap.compare([_row("f", {"gold": True}, {"gold": "a"})], [_row("f", {"gold": False}, {"gold": "b"})])
        self.assertEqual((c["flips"], len(c["setup_changed"])), ([], 1))

    def test_na_and_missing_are_listed_apart(self):
        c = scorer_swap.compare([_row("f", {"partial": "n/a: one output", "gold": True}, {"gold": "a"})],
                                [_row("f", {"partial": False, "gold": True, "values_shifted": False},
                                      {"partial": "z", "gold": "a", "values_shifted": "q"})])
        self.assertEqual(c["same"], 1)
        self.assertEqual(sorted(m["probe"] for m in c["missing"]), ["partial", "values_shifted"])

    def test_markdown_summarises(self):
        md = scorer_swap.markdown(scorer_swap.compare([], []), "abc")
        self.assertIn("0 verdicts unchanged", md)


class SwapEndToEnd(unittest.TestCase):
    def test_same_revision_has_no_flips(self):
        rev = "HEAD"
        tmp = Path(tempfile.mkdtemp(prefix="swap-test-"))
        scorer_swap.extract(rev, tmp)
        self.assertTrue((tmp / "evals" / "audit.py").exists())
        old = scorer_swap.audit_tree(tmp, ["checklist"], 1)
        new = scorer_swap.audit_tree(tmp, ["checklist"], 1)
        c = scorer_swap.compare(old, new)
        self.assertEqual((c["flips"], c["setup_changed"]), ([], []))
        self.assertGreater(c["same"], 5)

    def test_detail_has_digest_only_where_probe_applies(self):
        d = audit.audit_family_detail(ChecklistTask, 0)
        for probe, (verdict, digest) in d.items():
            if isinstance(verdict, str) and verdict.startswith("n/a"):
                self.assertIsNone(digest, probe)
            else:
                self.assertIsNotNone(digest, probe)


if __name__ == "__main__":
    unittest.main()
