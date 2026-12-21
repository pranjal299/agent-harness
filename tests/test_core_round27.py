"""Lead round 27: every tool call keeps exactly one result in the history, also when a turn is cancelled or
crashes mid-tool and the session goes on (vHarness, arXiv 2612.20556: async/stateful harness bugs)."""
from __future__ import annotations

import unittest

from harness import Agent, pairing
from harness.agent import SimClock
from harness.config import HarnessConfig
from harness.models.scripted import ScriptedModel, call
from harness.types import Message, ModelResponse, ToolCall
from tests.test_harness import ws


def tc(i, name="bash"):
    return ToolCall(f"c{i}", name, {"command": f"echo {i}"})


def paired(msgs) -> bool:
    pending: list[str] = []
    for m in msgs:
        if m.role == "tool":
            if m.tool_call_id not in pending:
                return False
            pending.remove(m.tool_call_id)
            continue
        if pending:
            return False
        if m.role == "assistant":
            pending = [c.id for c in m.tool_calls]
    return not pending


class Repair(unittest.TestCase):
    def test_sound_history_is_returned_as_is(self):
        h = [Message("user", "t"), Message("assistant", "", [tc(1)]), Message("tool", "1", tool_call_id="c1", name="bash"),
             Message("assistant", "done")]
        out, filled, orphans = pairing.repair(h)
        self.assertIs(out, h)
        self.assertEqual((filled, orphans), (0, 0))

    def test_missing_results_filled_in_place(self):
        h = [Message("user", "t"), Message("assistant", "", [tc(1), tc(2)]),
             Message("tool", "1", tool_call_id="c1", name="bash"), Message("user", "next please")]
        out, filled, _ = pairing.repair(h)
        self.assertEqual(filled, 1)
        self.assertTrue(paired(out))
        self.assertEqual(out[3].tool_call_id, "c2")
        self.assertIn("interrupted", out[3].content)
        self.assertEqual(out[4].content, "next please")

    def test_late_result_becomes_a_note(self):
        h = [Message("user", "t"), Message("assistant", "ok"), Message("tool", "late!", tool_call_id="zz", name="bash")]
        out, filled, orphans = pairing.repair(h)
        self.assertEqual((filled, orphans), (0, 1))
        self.assertEqual(out[2].role, "user")
        self.assertIn("late!", out[2].content)
        self.assertTrue(paired(out))


class Cancel(unittest.TestCase):
    def _agent(self, script, hook):
        a = Agent(ScriptedModel(script), ws({}), HarnessConfig.full(), clock=SimClock())
        a.ctx.task_hooks["after_tool"] = hook
        return a

    def test_interrupt_mid_tool_leaves_a_valid_history_and_the_session_goes_on(self):
        n = {"k": 0}

        def hook(name, args, out):
            n["k"] += 1
            if n["k"] == 2:
                raise KeyboardInterrupt()

        script = [ModelResponse("", [call("bash", command="echo 1")]),
                  ModelResponse("", [call("bash", command="echo 2")]),
                  "stopped", ModelResponse("", [call("bash", command="echo 3")]), "all done"]
        a = self._agent(script, hook)
        with self.assertRaises(KeyboardInterrupt):
            a.run("t")
        self.assertTrue(paired(a.messages))
        self.assertIn("interrupted", a.messages[-1].content)
        self.assertEqual(a.stats.get("cancelled_calls"), 1)
        from evals.session import follow_up
        res = follow_up(a, "carry on")
        self.assertTrue(res.finished)
        self.assertTrue(paired(res.messages))

    def test_unexpected_tool_crash_ends_the_run_with_a_paired_history(self):
        def hook(name, args, out):
            raise RuntimeError("disk on fire")

        a = self._agent([ModelResponse("", [call("bash", command="echo 1")]), "done"], hook)
        res = a.run("t")
        self.assertIn("RuntimeError", res.error or "")
        self.assertTrue(paired(res.messages))

    def test_broken_history_repaired_before_the_next_request(self):
        seen = []

        class Spy(ScriptedModel):
            def complete(self, req):
                seen.append(paired(req.messages))
                return super().complete(req)

        a = Agent(Spy(["done"]), ws({}), HarnessConfig.full(), clock=SimClock())
        broken = [Message("user", "t"), Message("assistant", "", [tc(9)])]

        def restore():
            a.messages = list(broken) + [Message("user", "go on")]
            return True

        a._load_checkpoint = restore
        res = a.run("t", resume=True)
        self.assertTrue(res.finished)
        self.assertTrue(all(seen))
        self.assertEqual(res.stats.get("cancelled_calls"), 1)


if __name__ == "__main__":
    unittest.main()
