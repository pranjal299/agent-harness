"""Lead round 11: the text tier of loop detection (text_loop_detection)."""
from __future__ import annotations

import unittest

from harness import Agent
from harness.agent import MAX_TEXT_REFUSALS
from harness.config import HarnessConfig
from harness.loop import LoopDetector, normalize_text, repeated_chunk
from harness.models.scripted import ScriptedModel, call
from harness.types import ModelResponse
from tests.test_harness import ws

DEGENERATE = "Final answer: " + "the config value must be set to forty two in settings. " * 8
SAME = "I believe the task is complete; all requested changes are in place and verified."


class Unit(unittest.TestCase):
    def test_code_blocks_and_case_ignored(self):
        self.assertEqual(normalize_text("Hello  World\n```py\nx=1\n```"), "hello world")

    def test_repeated_chunk(self):
        self.assertGreaterEqual(repeated_chunk(normalize_text(DEGENERATE, mask=False)), 5)
        self.assertEqual(repeated_chunk("a varied reply with no repeated passage at all " * 1), 0)

    def test_long_reply_reusing_a_phrase_is_not_a_loop(self):
        phrase = "see the section on configuration loading in the main readme file. "
        parts = [f"Point {i}: the module number {i} handles case {i * 7} and logs result {i * 13}; {phrase}" for i in range(6)]
        filler = " ".join(f"Detail {i} explains a separate behaviour with its own wording and numbers {i * 31}." for i in range(40))
        self.assertEqual(repeated_chunk(normalize_text(" ".join(parts) + " " + filler, mask=False)), 0)

    def test_numbered_status_list_is_not_a_loop(self):
        lines = "\n".join(f"- test_case_{i:03d} in tests/test_module_{i % 7}.py passed in {i * 3} ms with no warnings" for i in range(60))
        self.assertEqual(repeated_chunk(normalize_text(lines, mask=False)), 0)

    def test_table_borders_are_not_a_loop(self):
        self.assertEqual(repeated_chunk(normalize_text("|---|---|---|\n" * 50)), 0)

    def test_repeated_code_is_not_a_loop(self):
        d = LoopDetector()
        code = "```\n" + "print('same line of code here, repeated')\n" * 20 + "```"
        self.assertIsNone(d.observe_text("Here is the file:\n" + code))

    def test_same_reply_three_times_in_four(self):
        d = LoopDetector()
        self.assertIsNone(d.observe_text(SAME))
        self.assertIsNone(d.observe_text("Something different that is long enough to count here."))
        msg = d.observe_text(SAME.upper())
        self.assertIsNone(msg)
        msg = d.observe_text(SAME)
        self.assertIn("same reply 3 times", msg)
        self.assertIsNone(d.observe_text(SAME))  # history cleared after a nudge

    def test_short_replies_ignored(self):
        d = LoopDetector()
        for _ in range(5):
            self.assertIsNone(d.observe_text("Done."))


class InAgent(unittest.TestCase):
    def test_degenerate_final_answer_is_retried(self):
        res = Agent(ScriptedModel([DEGENERATE, "The value must be 42."]), ws({})).run("t")
        self.assertTrue(res.finished)
        self.assertEqual(res.summary, "The value must be 42.")
        self.assertEqual(res.stats["text_loops"], 1)

    def test_degenerate_refusals_are_bounded(self):
        res = Agent(ScriptedModel([DEGENERATE] * (MAX_TEXT_REFUSALS + 2)), ws({})).run("t")
        self.assertTrue(res.finished)
        self.assertEqual(res.stats["text_loops"], MAX_TEXT_REFUSALS + 1)

    def test_repeated_prose_with_tool_calls_nudges(self):
        turns = [ModelResponse(SAME, [call("bash", command=f"echo {i}")]) for i in range(3)] + ["ok"]
        res = Agent(ScriptedModel(turns), ws({})).run("t")
        self.assertEqual(res.stats["text_loops"], 1)
        self.assertTrue(any("same reply 3 times" in m.content for m in res.messages if m.role == "tool"))

    def test_repeated_claims_after_failed_verify(self):
        turns = [SAME] * 3 + [ModelResponse("", [call("bash", command="echo fix")]), "fixed now"]
        state = {"n": 0}

        def verifier():
            state["n"] += 1
            return state["n"] > 3, "tests failed"
        res = Agent(ScriptedModel(turns), ws({}), verifier=verifier).run("t")
        self.assertEqual(res.stats["text_loops"], 1)
        notes = [m.content for m in res.messages if m.role == "user" and "Not finished" in m.content]
        self.assertTrue(any("same reply 3 times" in n for n in notes))

    def test_flag_off_keeps_old_behaviour(self):
        cfg = HarnessConfig.full().without("text_loop_detection")
        res = Agent(ScriptedModel([DEGENERATE]), ws({}), cfg).run("t")
        self.assertTrue(res.finished)
        self.assertEqual(res.stats["text_loops"], 0)


if __name__ == "__main__":
    unittest.main()
