"""Tests for result_keep_salient: which records survive when a long JSON list is cut."""
from __future__ import annotations

import json
import random
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel, call
from harness.tools import salient
from harness.tools.base import Tool
from harness.tools.shaping import shape
from harness.types import ToolSchema


def runs(n=400, seed=1):
    rng = random.Random(seed)
    return [{"id": i, "name": f"build-{i}", "conclusion": "success", "duration_s": rng.randint(100, 140)}
            for i in range(n)]


class PickTests(unittest.TestCase):
    def test_uniform_list_is_cut_at_the_top_as_before(self):
        keep, why = salient.pick(runs(), 25, salient.terms_from_args({"q": "build"}))
        self.assertEqual(keep, list(range(25)))
        self.assertEqual(why, {})

    def test_failed_record_past_the_cut_is_kept_in_order(self):
        rs = runs()
        rs[133]["conclusion"] = "failure"
        keep, why = salient.pick(rs, 25)
        self.assertIn(133, keep)
        self.assertEqual(len(keep), 25)
        self.assertEqual(keep, sorted(keep))
        self.assertEqual(keep[:10], list(range(10)))  # the head stays
        self.assertEqual(why[133], "error or failed status")

    def test_problem_signals(self):
        for rec in ({"status": "CrashLoopBackOff"}, {"error": "boom"}, {"ok": False}, {"exit_code": 2},
                    {"status_code": 503}, {"meta": {"level": "ERROR"}}, {"state": "timed out"}):
            self.assertTrue(salient.problem(rec), rec)
        for rec in ({"status": "running"}, {"error": None}, {"ok": True}, {"exit_code": 0}, {"status_code": 200},
                    {"errors": []}):
            self.assertFalse(salient.problem(rec), rec)

    def test_numeric_outlier_and_rare_text_value(self):
        rs = runs()
        rs[250]["duration_s"] = 3000
        rs[300]["runner"] = "x"
        for r in rs:
            r.setdefault("runner", "linux")
        rs[300]["runner"] = "windows"
        keep, why = salient.pick(rs, 25)
        self.assertEqual(why.get(250), "unusual value")
        self.assertEqual(why.get(300), "unusual value")

    def test_argument_words_only_when_most_records_lack_them(self):
        rs = runs()
        rs[311]["name"] = "deploy-hotfix-7"
        keep, why = salient.pick(rs, 25, salient.terms_from_args({"query": "hotfix builds", "limit": 50}))
        self.assertEqual(why.get(311), "matches your arguments")
        self.assertEqual(len(why), 1)  # "builds" is in no record, "build-" words in all: neither counts

    def test_stand_outs_capped_by_the_budget_head_kept(self):
        rs = runs()
        for i in range(100, 400, 5):
            rs[i]["conclusion"] = "failure"
        keep, why = salient.pick(rs, 25)
        self.assertEqual(len(keep), 25)
        self.assertEqual(keep[:10], list(range(10)))
        self.assertEqual(len(why), 15)

    def test_scalar_lists_cut_at_the_top(self):
        self.assertEqual(salient.pick(list(range(100)), 10), (list(range(10)), {}))

    def test_shape_note_names_positions(self):
        rs = runs()
        rs[133]["conclusion"] = "failure"
        out, _ = shape(json.dumps({"runs": rs}), 25, picker=lambda it, b: salient.pick(it, b))
        self.assertIn('"conclusion": "failure"', out)
        self.assertIn("375 more list items not shown (showing 25 of 400: the first 24, 1 with an error or failed "
                      "status (position 134))", out)

    def test_describe_ranges(self):
        self.assertEqual(salient._ranges([3, 4, 5, 9, 11, 12]), "3-5, 9, 11-12")


def catalog_tool(rs):
    def fn(ctx, args):
        return json.dumps({"workflow_runs": rs})
    return Tool(ToolSchema("list_runs", "List CI runs.", {"type": "object", "properties": {
        "branch": {"type": "string"}}}), fn, read_only=True)


class AgentTests(unittest.TestCase):
    def _run(self, cfg, rs, **args):
        m = ScriptedModel([[call("list_runs", **args)], [call("finish", summary="x")]])
        res = Agent(m, Path(tempfile.mkdtemp(prefix="hxs_")), cfg, catalog=[catalog_tool(rs)]).run("t")
        return [x.content for x in res.messages if x.role == "tool"][0]

    def test_on_by_default_keeps_the_failed_run(self):
        rs = runs()
        rs[200]["conclusion"] = "failure"
        rs[333]["name"] = "release-candidate"
        out = self._run(HarnessConfig.full(), rs, branch="release")
        self.assertIn("failure", out)
        self.assertIn("release-candidate", out)
        self.assertIn("position 201", out)
        off = self._run(HarnessConfig.full().without("result_keep_salient"), rs, branch="release")
        self.assertNotIn("failure", off)
        self.assertIn("only the first 25 of each list", off)

    def test_head_option(self):
        rs = runs()
        for i in range(100, 400, 5):
            rs[i]["conclusion"] = "failure"
        cfg = HarnessConfig.full()
        cfg.extra["result_keep_salient.head"] = 20
        out = self._run(cfg, rs)
        self.assertIn("the first 20, 5 with an error or failed status (positions 101, 106, 111, 116, 121)", out)


if __name__ == "__main__":
    unittest.main()
