"""MCP Tasks extension, SEP-2663 (tools round 32)."""
import shutil
import sys
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config
from harness.tools.mcp import TASKS_EXT, TaskStore
from harness.types import ToolCall

SERVER = str(Path(__file__).parent / "fixtures" / "fake_mcp_tasks.py")


class McpTasksTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.effects = self.ws / "effects.txt"

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def conf(self, **env):
        env = {"FAKE_EFFECTS": str(self.effects), **{k: str(v) for k, v in env.items()}}
        return {"mcpServers": {"ci": {"command": sys.executable, "args": [SERVER], "env": env}}}

    def cfg(self, on=True, max_call_s=20):
        base = HarnessConfig.full() if on else HarnessConfig.full().without("mcp_tasks")
        return replace(base, extra={**base.extra, "mcp.max_call_s": max_call_s})

    def runs(self):
        return self.effects.read_text().splitlines() if self.effects.exists() else []

    def call(self, loaded, cfg, **args):
        a = Agent(ScriptedModel([]), self.ws, cfg, catalog=loaded.tools)
        return str(a._execute_call(ToolCall("c", "ci__build", args))[1])

    def test_long_job_finishes_by_polling(self):
        cfg = self.cfg()
        with mcp_config.load(self.conf(), cfg, request_timeout_s=0.5) as loaded:
            out = self.call(loaded, cfg, seconds=1.0, effect="a")
            c = loaded.clients["ci"].counters
        self.assertIn("built a", out)
        self.assertEqual(self.runs(), ["a"])
        self.assertEqual(c["tasks"], 1)
        self.assertGreater(c["task_polls"], 1)
        self.assertFalse((self.ws / ".harness" / "mcp-tasks.json").exists())

    def test_without_flag_the_request_times_out(self):
        cfg = self.cfg(on=False)
        with mcp_config.load(self.conf(), cfg, request_timeout_s=0.5) as loaded:
            out = self.call(loaded, cfg, seconds=1.0, effect="a")
            self.assertFalse(loaded.clients["ci"].tasks_enabled)
        self.assertIn("timed out", out)

    def test_failed_task_is_an_error(self):
        cfg = self.cfg()
        with mcp_config.load(self.conf(), cfg, request_timeout_s=2) as loaded:
            out = self.call(loaded, cfg, seconds=0.1, outcome="fail")
        self.assertIn("compiler crashed", out)

    def test_input_required_is_cancelled_and_explained(self):
        cfg = self.cfg()
        with mcp_config.load(self.conf(), cfg, request_timeout_s=2) as loaded:
            out = self.call(loaded, cfg, seconds=0.1, outcome="input")
            self.assertEqual(loaded.clients["ci"].counters["task_cancels"], 1)
        self.assertIn("input this harness cannot give", out)
        self.assertIn("which branch?", out)

    def test_cap_cancels_the_task(self):
        cfg = self.cfg(max_call_s=0.4)
        with mcp_config.load(self.conf(), cfg, request_timeout_s=2) as loaded:
            out = self.call(loaded, cfg, seconds=1.0, effect="late")
            time.sleep(1.0)
            self.assertEqual(loaded.clients["ci"].counters["task_cancels"], 1)
        self.assertIn("still working", out)
        self.assertEqual(self.runs(), [])

    def test_ttl_expiry(self):
        cfg = self.cfg()
        with mcp_config.load(self.conf(FAKE_TTL_MS=50), cfg, request_timeout_s=2) as loaded:
            out = self.call(loaded, cfg, seconds=1.0, effect="x")
        self.assertIn("time to live", out)

    def test_restart_resumes_the_same_task(self):
        cfg = self.cfg()
        with mcp_config.load(self.conf(), cfg, request_timeout_s=2) as loaded:
            client = loaded.clients["ci"]
            args = {"seconds": 0.6, "effect": "deploy"}
            # the first run started the task, wrote its id and then died before the result came back
            res = client.request("tools/call", {"name": "build", "arguments": args, "_meta": {
                "io.modelcontextprotocol/clientCapabilities": {"extensions": {TASKS_EXT: {}}}}})
            store = TaskStore(self.ws / ".harness")
            store.put(store.key("ci", "build", args), res["taskId"])
            out = self.call(loaded, cfg, **args)
            self.assertEqual(client.counters["tasks_resumed"], 1)
        self.assertIn("built deploy", out)
        self.assertEqual(self.runs(), ["deploy"])
        self.assertFalse((self.ws / ".harness" / "mcp-tasks.json").exists())

    def test_lost_task_is_not_resent(self):
        cfg = self.cfg()
        with mcp_config.load(self.conf(), cfg, request_timeout_s=2) as loaded:
            args = {"seconds": 0.1, "effect": "deploy"}
            store = TaskStore(self.ws / ".harness")
            store.put(store.key("ci", "build", args), "task-999")
            out = self.call(loaded, cfg, **args)
            self.assertIn("unknown task", out)
            self.assertEqual(self.runs(), [])
            self.assertIn("built deploy", self.call(loaded, cfg, **args))  # a retry starts afresh
        self.assertEqual(self.runs(), ["deploy"])

    def test_store_keeps_no_argument_values(self):
        store = TaskStore(self.ws / ".harness")
        store.put(store.key("ci", "build", {"token": "hunter2secret"}), "t1")
        self.assertNotIn("hunter2secret", (self.ws / ".harness" / "mcp-tasks.json").read_text())


if __name__ == "__main__":
    unittest.main()
