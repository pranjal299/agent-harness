"""Lead round 28: harness break tests on a scripted model, no provider (Minotauris break-test suite, DEV Dec 15
2026). Each case breaks the harness from outside the model's control and checks that the run ends cleanly:
a hanging command whose children hold its output open, a 200 KB tool result, a malformed tool-call argument
string, and two runs on one workspace at the same time. Kill mid-run and cancel during a write are covered by
tests/test_core_round27.py and tests/test_atomic_writes.py."""
from __future__ import annotations

import os
import threading
import time
import unittest

from harness import Agent
from harness.agent import SimClock
from harness.config import HarnessConfig
from harness.models.scripted import ScriptedModel, call
from harness.types import ModelResponse, ToolCall
from tests.test_core_round27 import paired
from tests.test_harness import ws


def tool_results(a):
    return [m for m in a.messages if m.role == "tool"]


class Break(unittest.TestCase):
    def test_hanging_command_with_children_holding_output_is_stopped(self):
        tag = f"hxbreak{os.getpid()}"
        cmd = f"(sleep 600; echo {tag}) & (sleep 600; echo {tag}) & sleep 600"
        cfg = HarnessConfig.full()
        cfg.extra["bash_timeout_background.max_jobs"] = 0  # always stop, never move to the background
        a = Agent(ScriptedModel([ModelResponse("", [call("bash", command=cmd, timeout=1)]), "done"]), ws({}), cfg,
                  clock=SimClock())
        t0 = time.monotonic()
        res = a.run("t")
        self.assertLess(time.monotonic() - t0, 30)
        self.assertTrue(res.finished)
        self.assertTrue(paired(res.messages))
        out = tool_results(a)[0].content
        self.assertIn("1s", out)
        time.sleep(0.3)
        left = [p for p in os.listdir("/proc") if p.isdigit() and self._cmdline(p).find(tag) >= 0]
        self.assertEqual(left, [], "processes from the stopped command are still running")

    @staticmethod
    def _cmdline(pid: str) -> str:
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                return f.read().replace(b"\0", b" ").decode(errors="replace")
        except OSError:
            return ""

    def test_huge_tool_result_does_not_flood_the_history(self):
        a = Agent(ScriptedModel([ModelResponse("", [call("bash", command="head -c 204800 /dev/zero | tr '\\0' x")]),
                                 "done"]), ws({}), HarnessConfig.full(), clock=SimClock())
        res = a.run("t")
        self.assertTrue(res.finished)
        out = tool_results(a)[0].content
        self.assertLess(len(out), 60_000)
        self.assertGreater(len(out), 100)

    def test_malformed_argument_json_gets_an_error_result_and_the_run_goes_on(self):
        bad = ToolCall("c_bad", "bash", None, raw_args='{"command": "echo hi')
        bad2 = ToolCall("c_bad2", "bash", None, raw_args='not json at all {{{')
        a = Agent(ScriptedModel([ModelResponse("", [bad, bad2]), "done"]), ws({}), HarnessConfig.full(),
                  clock=SimClock())
        res = a.run("t")
        self.assertIsNone(res.error)
        self.assertTrue(res.finished)
        self.assertTrue(paired(res.messages))
        self.assertEqual(len(tool_results(a)), 2)

    def test_argument_repair_never_raises(self):
        from harness.repair import parse_args, repair_json
        from harness.tools.base import ToolError
        for raw in ["not json {{{", "{" * 5000, "[" * 100000, '{"a": {1, 2}}', "{'a': b'x'}", '{"a": 1j}', "",
                    "```json\n{oops```", '{"command": "echo hi']:
            v = repair_json(raw)
            self.assertTrue(v is None or isinstance(v, dict))
            if v is not None:
                import json
                json.dumps(v)
            with self.subTest(raw=raw[:20]):
                try:
                    parse_args(raw, None, True)
                except ToolError:
                    pass

    def test_second_run_on_a_busy_workspace_stops_before_touching_its_state(self):
        d = ws({"f.txt": "a"})
        started, release = threading.Event(), threading.Event()

        def hold(name, args, out):
            started.set()
            release.wait(10)

        cfg = HarnessConfig.full()
        self.assertTrue(cfg.checkpointing)
        first = Agent(ScriptedModel([ModelResponse("", [call("bash", command="echo first")]), "done"]), d, cfg,
                      clock=SimClock())
        first.ctx.task_hooks["after_tool"] = hold
        out = {}
        t = threading.Thread(target=lambda: out.setdefault("r", first.run("t")))
        t.start()
        self.assertTrue(started.wait(10))
        ckpt = first.checkpoint_path.read_text() if first.checkpoint_path.exists() else None
        second = Agent(ScriptedModel([ModelResponse("", [call("bash", command="echo second > f.txt")]), "done"]), d,
                       HarnessConfig.full(), clock=SimClock())
        r2 = second.run("t2")
        self.assertFalse(r2.finished)
        self.assertIn("another run", r2.error or "")
        self.assertEqual(second.stats["model_calls"], 0)
        self.assertEqual((d / "f.txt").read_text(), "a")
        now = first.checkpoint_path.read_text() if first.checkpoint_path.exists() else None
        self.assertEqual(now, ckpt)
        release.set()
        t.join(10)
        self.assertTrue(out["r"].finished)
        third = Agent(ScriptedModel(["done"]), d, HarnessConfig.full(), clock=SimClock())
        self.assertTrue(third.run("t3").finished, "the lock must be released when a run ends")

    def test_lock_is_not_taken_without_checkpointing(self):
        d = ws({})
        cfg = HarnessConfig.full()
        cfg.checkpointing = False
        a = Agent(ScriptedModel(["done"]), d, cfg, clock=SimClock())
        self.assertTrue(a.run("t").finished)
        self.assertFalse((d / ".harness" / "run.lock").exists())


if __name__ == "__main__":
    unittest.main()
