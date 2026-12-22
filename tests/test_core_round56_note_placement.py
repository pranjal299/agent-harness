"""Lead round 56: notes_after_results puts the harness's tail notes after the tool results as their own text
(Anthropic Haiku 5.5 guide: harness notices separate from tool_result, not inside it). Off by default; with the
flag off, the note stays appended to the last tool result as before, byte for byte."""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.anthropic import render
from harness.models.scripted import ScriptedModel, call


def _run(cfg):
    ws = Path(tempfile.mkdtemp())
    try:
        (ws / "a.txt").write_text("hello\n")
        script = [call("read_file", path="a.txt"), call("read_file", path="a.txt"),
                  call("read_file", path="a.txt"), call("finish", summary="done")]
        a = Agent(ScriptedModel(script), ws, cfg)
        res = a.run("read a.txt")
        return a, res
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _cfg(on: bool):
    cfg = HarnessConfig.full(max_steps=4, budget_warnings=True)
    return cfg.with_("notes_after_results") if on else cfg


class NotePlacement(unittest.TestCase):
    def test_default_is_off(self):
        self.assertFalse(HarnessConfig.full().on("notes_after_results"))

    def test_off_appends_inside_the_last_tool_result(self):
        a, res = _run(_cfg(False))
        tools = [m for m in a.messages if m.role == "tool" and "steps left" in m.content]
        self.assertTrue(tools, "the budget note should sit inside a tool result")
        self.assertFalse(any(m.meta.get("harness_note") for m in a.messages))
        self.assertNotIn("notes_after_results", res.stats)

    def test_on_sends_the_note_as_its_own_text_after_the_results(self):
        a, res = _run(_cfg(True))
        self.assertFalse(any(m.role == "tool" and "steps left" in m.content for m in a.messages))
        notes = [i for i, m in enumerate(a.messages) if m.meta.get("harness_note")]
        self.assertTrue(notes)
        for i in notes:
            self.assertEqual(a.messages[i].role, "user")
            self.assertEqual(a.messages[i - 1].role, "tool")  # right after the results it speaks of
        self.assertGreaterEqual(res.stats["notes_after_results"], 1)
        # Anthropic rendering: one user turn, tool_result blocks first, the note as a text block after them
        out, _ = render(a.messages, check=False)
        for turn in out:
            if turn["role"] != "user":
                continue
            kinds = [b["type"] for b in turn["content"]]
            if "text" in kinds and "tool_result" in kinds:
                self.assertEqual(kinds, sorted(kinds, key=lambda k: k != "tool_result"))
                self.assertIn("steps left", turn["content"][-1]["text"])
                break
        else:
            self.fail("no user turn with a tool_result followed by the note")

    def test_roles_still_alternate_and_tool_results_stay_paired(self):
        a, _ = _run(_cfg(True))
        out, _ = render(a.messages, check=False)
        roles = [t["role"] for t in out]
        self.assertTrue(all(x != y for x, y in zip(roles, roles[1:])))
        uses = {b["id"] for t in out if t["role"] == "assistant" for b in t["content"] if b["type"] == "tool_use"}
        results = {b["tool_use_id"] for t in out if t["role"] == "user" for b in t["content"]
                   if b["type"] == "tool_result"}
        self.assertEqual(uses, results)

    def test_critic_does_not_read_a_note_as_the_users_words(self):
        from harness.planning import critic
        a, _ = _run(_cfg(True))
        text = critic.trajectory(a, 20000)
        self.assertNotIn("[user]", text)


if __name__ == "__main__":
    unittest.main()
