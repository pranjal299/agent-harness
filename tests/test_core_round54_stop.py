"""Lead round 54: stopping a run mid-turn stops the calls of that turn that have not run yet (Stop Means Stop,
arXiv 2607.14166: in five of six frameworks a cancel or an approval pause let sibling calls in the same batch go
ahead). Round 27 made the history valid after an interrupt; this pins that nothing else in the batch runs."""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel, call
from tests.test_core_round27 import paired
from harness.tools.base import Tool
from harness.types import ModelResponse, ToolSchema


class StopMeansStop(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.ran = []

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def _tool(self, name, stop=False, read_only=False):
        def fn(ctx, args):
            self.ran.append(name)
            if stop:
                raise KeyboardInterrupt()  # the user's stop arrives while this call runs
            return f"{name} done"
        return Tool(ToolSchema(name, name, {"type": "object", "properties": {}}), fn, read_only=read_only)

    def _agent(self, calls, tools, cfg=None):
        cfg = cfg or HarnessConfig.full()
        return Agent(ScriptedModel([ModelResponse("", calls), "never reached"]), self.ws, cfg, clock=SimClock(),
                     catalog=tools)

    def test_writes_after_the_interrupted_one_do_not_run(self):
        tools = [self._tool("send_a", stop=True), self._tool("send_b"), self._tool("send_c")]
        a = self._agent([call("send_a"), call("send_b"), call("send_c")], tools)
        with self.assertRaises(KeyboardInterrupt):
            a.run("t")
        self.assertEqual(self.ran, ["send_a"])
        self.assertTrue(paired(a.messages))
        self.assertEqual(a.stats.get("cancelled_calls"), 3)

    def test_stop_from_a_policy_hook_before_a_call_runs_nothing(self):
        tools = [self._tool("send_a"), self._tool("send_b")]
        a = self._agent([call("send_a"), call("send_b")], tools)
        original = a._run_tool_fn

        def stopping(tool, c, args):
            raise KeyboardInterrupt()
        a._run_tool_fn = stopping
        with self.assertRaises(KeyboardInterrupt):
            a.run("t")
        a._run_tool_fn = original
        self.assertEqual(self.ran, [])
        self.assertTrue(paired(a.messages))

    def test_a_crash_in_one_call_does_not_skip_the_stop_rules(self):
        # with tool_crash_as_error, an ordinary exception fails one call and the batch goes on, but an interrupt
        # (BaseException) is never turned into a result
        def boom(ctx, args):
            self.ran.append("flaky")
            raise ConnectionError("reset")
        tools = [Tool(ToolSchema("flaky", "x", {"type": "object", "properties": {}}), boom), self._tool("send_b")]
        a = self._agent([call("flaky"), call("send_b")], tools)
        a.run("t")
        self.assertEqual(self.ran, ["flaky", "send_b"])


if __name__ == "__main__":
    unittest.main()
