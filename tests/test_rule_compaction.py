"""rule_compaction: compaction with no model call; older outputs cut to their heads, calls kept exactly."""
from __future__ import annotations

import dataclasses
import unittest

from harness.agent import Agent, SimClock
from harness.models.scripted import ScriptedModel
from tests.test_context_flags import _cfg, _reads, _workspace


def _run(cfg, n=14):
    model = ScriptedModel(_reads(n), compact_text="SUMMARY")
    a = Agent(model, _workspace(n_files=n), cfg, clock=SimClock())
    res = a.run("read all")
    return res, a, model


class RuleCompactionTest(unittest.TestCase):
    def setUp(self):
        self.base = _cfg(context_window=24_000).without("clear_old_tool_results").with_("rule_compaction")

    def test_no_model_call_and_outputs_cut(self):
        cfg = dataclasses.replace(self.base, extra={**self.base.extra, "context.rule_target_frac": 1.0})
        res, a, model = _run(cfg)
        self.assertGreaterEqual(res.stats["compactions"], 1)
        self.assertEqual(res.stats.get("rule_compactions"), res.stats["compactions"])
        self.assertFalse([r for r in model.requests if r.purpose == "compact"])
        self.assertIn("compacted without a summary", a.messages[0].content)
        self.assertNotIn("SUMMARY", a.messages[0].content)
        cut = [m for m in a.messages if m.meta.get("cut")]
        self.assertTrue(cut)
        for m in cut:
            self.assertIn("were cut at compaction", m.content)

    def test_calls_kept_or_logged(self):
        res, a, _ = _run(self.base)
        kept = {c.args.get("path") for m in a.messages if m.role == "assistant" for c in m.tool_calls}
        logged = a.messages[0].content
        for i in range(14):
            p = f"f{i}.txt"
            self.assertTrue(p in kept or p in logged, p)  # every read is still visible, exactly

    def test_drops_oldest_turns_when_too_large(self):
        cfg = dataclasses.replace(self.base, extra={**self.base.extra, "context.rule_result_chars": 100_000,
                                                    "context.rule_target_frac": 0.2})
        res, a, _ = _run(cfg)
        self.assertGreater(res.stats.get("rule_dropped_turns", 0), 0)
        self.assertIn("dropped to make room", a.messages[0].content)
        self.assertEqual(a.messages[1].role, "assistant")  # starts on a whole turn

    def test_long_arguments_cut(self):
        from harness.context.manager import _rule_compact
        from harness.types import Message, ToolCall
        a = Agent(ScriptedModel([]), _workspace(n_files=1), self.base, clock=SimClock())
        a.task_prompt = "t"
        a.messages = [Message("user", "t"),
                      Message("assistant", "x" * 900, tool_calls=[ToolCall("1", "write_file", {"path": "a", "content": "y" * 900})]),
                      Message("tool", "z" * 900, tool_call_id="1", name="write_file")] + \
                     [Message("assistant", "", tool_calls=[ToolCall(str(k), "list_dir", {})]) for k in range(2, 9)]
        _rule_compact(a)
        call = a.messages[1].tool_calls[0]
        self.assertEqual(call.args["path"], "a")
        self.assertLess(len(call.args["content"]), 400)
        self.assertLess(len(a.messages[1].content), 400)
        self.assertLess(len(a.messages[2].content), 600)

    def _unused_case(self, keep_chars):
        from harness.context.manager import _rule_compact
        from harness.types import Message, ToolCall
        cfg = dataclasses.replace(self.base, extra={**self.base.extra, "context.rule_keep_unused_chars": keep_chars,
                                                    "context.rule_target_frac": 100.0})
        a = Agent(ScriptedModel([]), _workspace(n_files=1), cfg, clock=SimClock())
        a.task_prompt = "t"
        body = "filler line\n" * 60
        a.messages = [Message("user", "t"),
                      Message("assistant", "", tool_calls=[ToolCall("1", "read_file", {"path": "a.md"})]),
                      Message("tool", body + "KEY-A=alpha77\n", tool_call_id="1", name="read_file", meta={"args": {"path": "a.md"}}),
                      Message("assistant", "", tool_calls=[ToolCall("2", "note", {"text": "KEY-A=alpha77"}),
                                                          ToolCall("3", "read_file", {"path": "b.md"})]),
                      Message("tool", "Noted.", tool_call_id="2", name="note"),
                      Message("tool", body + "KEY-B=beta88\n", tool_call_id="3", name="read_file", meta={"args": {"path": "b.md"}}),
                      Message("assistant", "", tool_calls=[ToolCall("4", "note", {})]),
                      Message("tool", "Error: invalid arguments", tool_call_id="4", name="note", meta={"error": True})] + \
                     [Message("assistant", "", tool_calls=[ToolCall(str(k), "list_dir", {})]) for k in range(5, 12)]
        _rule_compact(a)
        return a

    def test_keeps_unused_output_whole(self):
        a = self._unused_case(8_000)
        self.assertIn("KEY-B=beta88", a.messages[5].content)  # its note failed: kept whole
        self.assertNotIn("KEY-A=alpha77", a.messages[2].content)  # noted later: cut as usual
        self.assertEqual(a.stats.get("rule_kept_unused"), 1)

    def test_unused_budget_zero_and_capped(self):
        self.assertNotIn("KEY-B=beta88", self._unused_case(0).messages[5].content)
        self.assertNotIn("KEY-B=beta88", self._unused_case(100).messages[5].content)  # larger than the budget

    def test_off_by_default(self):
        from harness.config import HarnessConfig, recommended
        self.assertFalse(HarnessConfig.full().on("rule_compaction"))
        self.assertFalse(recommended().on("rule_compaction"))


if __name__ == "__main__":
    unittest.main()
