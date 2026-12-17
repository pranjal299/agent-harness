"""Lead round 9: a reply cut off at the output cap is continued, not taken as the final answer."""
from __future__ import annotations

import unittest

from harness import Agent
from harness.agent import CAP_NOTE, MAX_CAP_CONTINUES
from harness.config import HarnessConfig
from harness.models.scripted import ScriptedModel, call
from harness.types import ModelResponse
from tests.test_harness import ws


def _capped(text: str) -> ModelResponse:
    return ModelResponse(text, stop_reason="max_tokens")


class ContinueOnCap(unittest.TestCase):
    def test_cut_off_text_is_not_the_answer(self):
        model = ScriptedModel([_capped("The fix is to change"), "line 3 of app.py. Done."])
        res = Agent(model, ws({})).run("t")
        self.assertTrue(res.finished)
        self.assertEqual(res.summary, "line 3 of app.py. Done.")
        self.assertEqual(res.stats["capped_replies"], 1)
        self.assertEqual(res.stats["cap_continues"], 1)
        self.assertTrue(any(m.role == "user" and m.content == CAP_NOTE for m in res.messages))

    def test_openai_length_counts_too(self):
        model = ScriptedModel([ModelResponse("partial", stop_reason="length"), "rest"])
        res = Agent(model, ws({})).run("t")
        self.assertEqual(res.summary, "rest")

    def test_streak_is_bounded(self):
        model = ScriptedModel([_capped(f"part {i}") for i in range(MAX_CAP_CONTINUES + 2)])
        res = Agent(model, ws({})).run("t")
        self.assertTrue(res.finished)
        self.assertEqual(res.stats["cap_continues"], MAX_CAP_CONTINUES)
        self.assertEqual(res.summary, f"part {MAX_CAP_CONTINUES}")

    def test_streak_resets_after_a_tool_turn(self):
        script = [_capped("a"), [call("bash", command="echo hi")]] + [_capped(f"b{i}") for i in range(MAX_CAP_CONTINUES)] + ["end"]
        res = Agent(ScriptedModel(script), ws({})).run("t")
        self.assertEqual(res.summary, "end")
        self.assertEqual(res.stats["cap_continues"], 1 + MAX_CAP_CONTINUES)

    def test_off_keeps_old_behaviour(self):
        cfg = HarnessConfig.full().without("continue_on_cap")
        res = Agent(ScriptedModel([_capped("cut"), "never"]), ws({}), cfg).run("t")
        self.assertEqual(res.summary, "cut")
        self.assertEqual(res.stats["capped_replies"], 1)
        self.assertEqual(res.stats["cap_continues"], 0)

    def test_normal_reply_unchanged(self):
        res = Agent(ScriptedModel(["all done"]), ws({})).run("t")
        self.assertEqual(res.summary, "all done")
        self.assertEqual(res.stats["capped_replies"], 0)


if __name__ == "__main__":
    unittest.main()
