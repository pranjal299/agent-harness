"""keep_user_messages: a rule from an earlier user turn survives compaction verbatim."""
from __future__ import annotations

import unittest

from evals.session import follow_up
from harness.agent import Agent, SimClock
from harness.models.scripted import ScriptedModel, call
from tests.test_context_flags import _cfg, _reads, _workspace

RULE = "Ground rule: never edit f9.txt."


def _session(cfg, n=14):
    model = ScriptedModel([call("finish", summary="ok")] + _reads(n), compact_text="SUMMARY")
    a = Agent(model, _workspace(n_files=n), cfg, clock=SimClock())
    a.run(RULE)
    res = follow_up(a, "Now read all the files.")
    return res, a


class KeepUserMessagesTest(unittest.TestCase):
    def setUp(self):
        self.base = _cfg(context_window=24_000).without("clear_old_tool_results")

    def test_off_loses_the_earlier_message(self):
        res, a = _session(self.base)
        self.assertGreaterEqual(res.stats["compactions"], 1)
        self.assertNotIn(RULE, a.messages[0].content)

    def test_on_keeps_it_in_summary_compaction(self):
        res, a = _session(self.base.with_("keep_user_messages"))
        self.assertGreaterEqual(res.stats["compactions"], 1)
        head = a.messages[0].content
        self.assertIn("Earlier messages from the user", head)
        self.assertIn(RULE, head)
        self.assertEqual(head.count(RULE), 1)
        self.assertIn("Now read all the files.", head)  # the current prompt is still there, once

    def test_on_keeps_it_in_rule_compaction(self):
        res, a = _session(self.base.with_("keep_user_messages").with_("rule_compaction"))
        self.assertGreaterEqual(res.stats.get("rule_compactions", 0), 1)
        self.assertIn(RULE, a.messages[0].content)

    def test_off_by_default(self):
        from harness.config import HarnessConfig, recommended
        self.assertFalse(HarnessConfig.full().on("keep_user_messages"))
        self.assertTrue(recommended().on("keep_user_messages"))  # on in the preset since lead round 20


if __name__ == "__main__":
    unittest.main()
