"""A rebuilt first message carries the agent's notes once, as "Your notes:" (annotated by held_value_check),
not also inside the opening as notes from earlier sessions (context-round45.md)."""
from __future__ import annotations

import dataclasses
import unittest

from harness import context
from harness.agent import Agent, SimClock
from harness.context import userturns
from harness.models.scripted import ScriptedModel, call
from tests.test_context_flags import _cfg, _workspace


def _boot(cfg):
    return dataclasses.replace(cfg, env_bootstrap=True)


def _agent(cfg):
    cfg = _boot(cfg)
    ws = _workspace(n_files=2)
    (ws / "state.json").write_text('{"build": 1999}\n')
    a = Agent(ScriptedModel([call("read_file", "r1", path="state.json"), call("note", "n1", text="build is 1999"),
                             call("finish", summary="done")]), ws, cfg, clock=SimClock())
    a.run("Report the build.")
    return a, ws


class RebuildNotesOnceTest(unittest.TestCase):
    def test_reset_rebuild_has_notes_once(self):
        a, _ = _agent(_cfg().with_("context_reset"))
        self.assertTrue(a.config.notes_memory)
        context.compact(a)
        first = a.messages[0].content
        self.assertEqual(first.count("build is 1999"), 1)
        self.assertNotIn("notes-from-earlier-sessions", first)
        self.assertIn("Your notes:", first)

    def test_opening_keeps_snapshot_and_config(self):
        a, _ = _agent(_cfg())
        cfg = a.config
        head = userturns.opening(a)
        self.assertIn("<workspace-snapshot>", head)
        self.assertNotIn("build is 1999", head)
        self.assertIs(a.config, cfg)

    def test_notes_from_earlier_sessions_still_shown(self):
        a, ws = _agent(_cfg().with_("context_reset"))
        b = Agent(ScriptedModel([call("finish", summary="done")]), ws, _boot(_cfg().with_("context_reset")),
                  clock=SimClock())
        b.run("Again.")
        self.assertIn("build is 1999", b.messages[0].content)  # the session's own first message still has them
        context.compact(b)
        self.assertEqual(b.messages[0].content.count("build is 1999"), 1)


if __name__ == "__main__":
    unittest.main()
