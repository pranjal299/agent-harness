"""cached_compaction: the summary is asked for on the agent's own cached request, not a fresh one."""
from __future__ import annotations

import dataclasses
import unittest

from harness.agent import Agent, SimClock
from harness.context.manager import COMPACT_ASK
from harness.models.scripted import ScriptedModel
from tests.test_context_flags import _cfg, _reads, _workspace


def _run(cfg, n=14):
    model = ScriptedModel(_reads(n), compact_text="SUMMARY")
    a = Agent(model, _workspace(n_files=n), cfg, clock=SimClock())
    res = a.run("Read every file.")
    return res, a, model


class CachedCompactionTest(unittest.TestCase):
    def setUp(self):
        self.base = dataclasses.replace(_cfg(context_window=24_000).without("clear_old_tool_results"), compaction_trigger=0.5)

    def test_off_sends_a_fresh_transcript(self):
        res, a, model = _run(self.base)
        req = [r for r in model.requests if r.purpose == "compact"][0]
        self.assertEqual(req.tools, [])
        self.assertEqual(len(req.messages), 1)

    def test_on_appends_one_message_to_the_agents_request(self):
        res, a, model = _run(self.base.with_("cached_compaction"))
        self.assertGreaterEqual(res.stats["compactions"], 1)
        self.assertGreaterEqual(res.stats["cached_compactions"], 1)
        i = next(i for i, r in enumerate(model.requests) if r.purpose == "compact")
        req, prev = model.requests[i], model.requests[i - 1]
        self.assertEqual([t.name for t in req.tools], [t.name for t in prev.tools])
        self.assertEqual(req.system, prev.system)
        self.assertEqual(req.messages[:-1], prev.messages + req.messages[len(prev.messages):-1])
        self.assertTrue(req.messages[-1].content.startswith(COMPACT_ASK))
        self.assertIn("SUMMARY", a.messages[0].content)  # the summary still replaces the history

    def test_on_reads_the_cache_and_costs_less(self):
        off, _, _ = _run(self.base)
        on, _, _ = _run(self.base.with_("cached_compaction"))
        self.assertGreater(on.usage.cache_read_tokens, off.usage.cache_read_tokens)
        self.assertLess(on.usage.cost(), off.usage.cost())

    def test_falls_back_when_the_request_would_not_fit(self):
        cfg = dataclasses.replace(self.base.with_("cached_compaction"), compaction_trigger=0.99)
        res, a, model = _run(cfg)
        if res.stats["compactions"]:
            self.assertGreaterEqual(res.stats.get("cached_compaction_fallback", 0), 1)

    def test_off_in_full_on_in_recommended(self):
        from harness.config import HarnessConfig, recommended
        self.assertFalse(HarnessConfig.full().on("cached_compaction"))
        self.assertTrue(recommended().on("cached_compaction"))  # lead round 24


if __name__ == "__main__":
    unittest.main()
