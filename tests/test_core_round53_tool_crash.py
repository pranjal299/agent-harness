"""Lead round 53: an unexpected exception from a tool's own code fails that call, not the run (flag
tool_crash_as_error). Hooks keep ending the run (round 27), and exceptions meant to stop a run pass through."""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel, call
from harness.tools.base import Tool
from harness.types import ToolSchema


def _tool(name, exc):
    def fn(ctx, args):
        raise exc
    return Tool(ToolSchema(name, name, {"type": "object", "properties": {}}), fn)


class ToolCrashAsError(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def _run(self, exc, cfg=None):
        script = [call("flaky"), call("finish", summary="done another way")]
        a = Agent(ScriptedModel(script), self.ws, cfg or HarnessConfig.full(), catalog=[_tool("flaky", exc)])
        return a, a.run("t")

    def test_oserror_fails_the_call_and_the_run_goes_on(self):
        a, res = self._run(ConnectionResetError("peer reset"))
        self.assertIsNone(res.error)
        self.assertTrue(res.finished)
        out = [m for m in a.messages if m.role == "tool" and m.name == "flaky"][0]
        self.assertTrue(out.meta["error"])
        self.assertIn("failed unexpectedly (ConnectionResetError: peer reset)", out.content)
        self.assertIn("may or may not have had effects", out.content)
        self.assertEqual(res.stats["tool_crashes"], 1)

    def test_flag_off_keeps_the_old_ending(self):
        a, res = self._run(RuntimeError("bug"), HarnessConfig.full().without("tool_crash_as_error"))
        self.assertFalse(res.finished)
        self.assertIn("RuntimeError", res.error or "")

    def test_exceptions_that_end_a_run_still_end_it(self):
        class BudgetStop(Exception):
            pass

        class Stop(Exception):
            ends_run = True
        for exc in (BudgetStop("budget: spent"), Stop("halt")):
            with self.subTest(exc=type(exc).__name__):
                a, res = self._run(exc)
                self.assertFalse(res.finished)
                self.assertIn(type(exc).__name__, res.error or "")


if __name__ == "__main__":
    unittest.main()
