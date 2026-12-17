"""anchored_compaction: the first summary is kept word for word and only the newer span is summarized again."""
from __future__ import annotations

import unittest

from harness.agent import Agent, SimClock
from tests.test_context_flags import _cfg, _reads, _workspace
from harness.models.scripted import ScriptedModel
from evals.suite import config_by_name


def _run(cfg, n=14):
    model = ScriptedModel(_reads(n), compact_text="SUMMARY")
    res = Agent(model, _workspace(n_files=n), cfg, clock=SimClock()).run("read all")
    compact_reqs = [r for r in model.requests if getattr(r, "purpose", "") == "compact"]
    return res, model, compact_reqs


class AnchoredCompactionTest(unittest.TestCase):
    def setUp(self):
        self.base = _cfg(context_window=12_000).without("clear_old_tool_results")

    def test_second_compaction_keeps_anchor_and_skips_it_in_the_summary_call(self):
        res, model, reqs = _run(self.base.with_("anchored_compaction"))
        self.assertGreaterEqual(res.stats["compactions"], 2)
        self.assertGreaterEqual(res.stats.get("anchored_compactions", 0), 1)
        later = reqs[1].messages[0].content
        self.assertIn("Summarize only the newer history", later)
        self.assertNotIn("SUMMARY", later)  # the earlier summary is not fed back in to be summarized again
        firsts = [r.messages[0].content for r in model.requests if r.messages and "Later work:" in r.messages[0].content]
        self.assertTrue(firsts)
        self.assertIn("SUMMARY\n\nLater work:\nSUMMARY", firsts[-1])

    def test_off_resummarizes_everything(self):
        res, _, reqs = _run(self.base)
        self.assertGreaterEqual(res.stats["compactions"], 2)
        self.assertEqual(res.stats.get("anchored_compactions", 0), 0)
        self.assertIn("SUMMARY", reqs[1].messages[0].content)

    def test_falls_back_when_anchor_is_too_big(self):
        cfg = self.base.with_("anchored_compaction")
        cfg = cfg.__class__(**{**cfg.__dict__, "extra": {**cfg.extra, "context.anchor_max_tokens": 0}})
        res, _, _ = _run(cfg)
        self.assertGreaterEqual(res.stats["compactions"], 2)
        self.assertEqual(res.stats.get("anchored_compactions", 0), 0)

    def test_off_in_recommended(self):
        self.assertFalse(config_by_name("recommended").on("anchored_compaction"))


if __name__ == "__main__":
    unittest.main()
