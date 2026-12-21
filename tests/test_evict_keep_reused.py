"""context.evict_keep_reused: a result whose values two or more later actions used stays; a value used once is
spent as before; copying a value into notes is not reuse (context-round48.md)."""
from __future__ import annotations

import dataclasses
import unittest

from harness.agent import Agent, SimClock
from harness.models.scripted import ScriptedModel, call
from tests.test_context_flags import _cfg, _workspace


def _run(extra, script, files):
    cfg = _cfg().with_("episode_eviction")
    cfg = dataclasses.replace(cfg, extra={**cfg.extra, "context.episode_trigger_tokens": 1, **extra})
    ws = _workspace(n_files=0)
    for name, body in files.items():
        (ws / name).write_text(body)
    a = Agent(ScriptedModel(script), ws, cfg, clock=SimClock())
    res = a.run("Do the work.")
    return {m.meta.get("args", {}).get("path"): m.content for m in a.messages if m.role == "tool" and m.name == "read_file"}, res


FILLER = "\n".join("filler words for the config file " * 3 for _ in range(30))
FILES = {"params.cfg": f"CODE=mig-x7k2qp\n{FILLER}\n", "a.cfg": f"PORT_A=4411\n{FILLER}\n", "b.cfg": f"PORT_B=5522\n{FILLER}\n"}
SCRIPT = [call("read_file", path="params.cfg"), call("read_file", path="a.cfg"),
          call("write_file", path="out_a.txt", content="CODE=mig-x7k2qp PORT_A=4411"), call("read_file", path="b.cfg"),
          call("write_file", path="out_b.txt", content="CODE=mig-x7k2qp PORT_B=5522"), call("note", text="PORT_B=5522"),
          call("finish", summary="done")]


class EvictKeepReusedTest(unittest.TestCase):
    def test_default_evicts_everything_used(self):
        out, _ = _run({}, SCRIPT, FILES)
        self.assertNotIn("CODE=mig-x7k2qp", out["params.cfg"])
        self.assertNotIn("PORT_A=4411", out["a.cfg"])

    def test_in_reuse_counts_actions(self):
        from harness.context.manager import _in_reuse
        from harness.types import Message, ToolCall
        params = Message("tool", "CODE=mig-x7k2qp\n" + FILLER, name="read_file", tool_call_id="r1")
        params.meta["args"] = {"path": "params.cfg"}
        def act(i, content):
            return Message("assistant", "", tool_calls=[ToolCall(f"w{i}", "write_file", {"path": f"o{i}", "content": content})])
        def noted(i):
            return Message("assistant", "", tool_calls=[ToolCall(f"n{i}", "note", {"text": "CODE=mig-x7k2qp"})])
        once = [params, act(1, "CODE=mig-x7k2qp")]
        twice = once + [act(2, "CODE=mig-x7k2qp")]
        with_note = once + [noted(3)]
        self.assertFalse(_in_reuse(once, params, set()))
        self.assertTrue(_in_reuse(twice, params, set()))
        self.assertFalse(_in_reuse(with_note, params, set()))
        self.assertTrue(_in_reuse(once, params, set(), reuse_min=1))
        self.assertFalse(_in_reuse(twice, params, {"w2"}))  # a failed action is not a use

    def test_a_note_is_not_reuse(self):
        script = [call("read_file", path="a.cfg"), call("note", text="PORT_A=4411"),
                  call("write_file", path="out_a.txt", content="PORT_A=4411"), call("read_file", path="b.cfg"),
                  call("write_file", path="out_b.txt", content="PORT_B=5522"), call("finish", summary="done")]
        out, _ = _run({"context.evict_keep_reused": True}, script, FILES)
        self.assertNotIn("PORT_A=4411", out["a.cfg"])  # one write plus a note: spent


if __name__ == "__main__":
    unittest.main()
