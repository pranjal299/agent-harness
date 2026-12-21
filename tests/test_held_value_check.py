"""held_value_check: a note whose source file changed is flagged once at the tail and marked where notes are shown."""
from __future__ import annotations

import unittest

from harness.agent import Agent, SimClock
from harness.context.heldvalues import _values
from harness.models.scripted import ScriptedModel, call
from tests.test_context_flags import _cfg, _workspace


def _run(cfg, script, ws=None):
    ws = ws or _workspace(n_files=2)
    (ws / "state.json").write_text('{"build": 1999}\n')
    model = ScriptedModel(script)
    a = Agent(model, ws, cfg, clock=SimClock())
    res = a.run("Report the build.")
    return res, a, ws


def _change_file(ws):
    """A scripted step that changes state.json behind the agent's back, then reads an unrelated file."""
    def step(req):
        (ws / "state.json").write_text('{"build": 2001}\n')
        return [call("read_file", "r2", path="f0.txt")]
    return step


class HeldValueCheckTest(unittest.TestCase):
    def _script(self, ws):
        return [call("read_file", "r1", path="state.json"), call("note", "n1", text="build is 1999"),
                _change_file(ws), call("read_notes", "rn"), call("finish", summary="done")]

    def test_values(self):
        self.assertEqual(_values("BUILD=1999 (from state/release.json)"), ["1999"])
        self.assertEqual(_values("owner is alice"), [])

    def test_changed_source_is_told_once_and_marked(self):
        ws = _workspace(n_files=2)
        res, a, _ = _run(_cfg().with_("held_value_check"), self._script(ws), ws)
        self.assertEqual(res.stats["held_values_linked"], 1)
        tools = [m for m in a.messages if m.role == "tool"]
        told = [m for m in tools if "state.json has changed since you noted" in m.content]
        self.assertEqual(len(told), 1)
        notes = [m for m in tools if m.name == "read_notes"][0]
        self.assertIn("build is 1999 [harness: state.json has changed since this was noted", notes.content)

    def test_reading_again_clears_it(self):
        ws = _workspace(n_files=2)
        script = [call("read_file", "r1", path="state.json"), call("note", "n1", text="build is 1999"),
                  _change_file(ws), call("read_file", "r3", path="state.json"), call("read_notes", "rn"),
                  call("finish", summary="done")]
        res, a, _ = _run(_cfg().with_("held_value_check"), script, ws)
        notes = [m for m in a.messages if m.role == "tool" and m.name == "read_notes"][0]
        self.assertNotIn("[harness:", notes.content)

    def test_own_edit_is_not_a_change(self):
        ws = _workspace(n_files=2)
        script = [call("read_file", "r1", path="state.json"), call("note", "n1", text="build is 1999"),
                  call("write_file", "w1", path="state.json", content='{"build": 2001}\n'),
                  call("read_notes", "rn"), call("finish", summary="done")]
        res, a, _ = _run(_cfg().with_("held_value_check"), script, ws)
        self.assertNotIn("held_values_stale", res.stats)
        notes = [m for m in a.messages if m.role == "tool" and m.name == "read_notes"][0]
        self.assertNotIn("[harness:", notes.content)

    def test_off(self):
        ws = _workspace(n_files=2)
        res, a, _ = _run(_cfg(), self._script(ws), ws)
        self.assertNotIn("held_values_linked", res.stats)
        self.assertFalse([m for m in a.messages if "has changed since" in m.content])

    def test_off_in_full_on_in_recommended(self):
        from harness.config import HarnessConfig, recommended
        self.assertFalse(HarnessConfig.full().on("held_value_check"))
        self.assertTrue(recommended().on("held_value_check"))  # lead round 25


if __name__ == "__main__":
    unittest.main()
