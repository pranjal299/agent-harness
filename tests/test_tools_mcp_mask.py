"""Masking tools an MCP server drops, to keep the prompt-cache prefix (tools round 21)."""
import json
import shutil
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config
from harness.tools.bench import mcp_cache
from harness.types import ToolCall

HERE = Path(__file__).parent
SERVER = str(HERE / "fixtures" / "fake_mcp_server.py")


def conf(mode="remove"):
    return {"mcpServers": {"fake": {"command": sys.executable, "args": [SERVER],
                                    "env": {"FAKE_LIST_CHANGED": "1", "FAKE_CHANGE_MODE": mode}}}}


def call(name, **args):
    call.n = getattr(call, "n", 0) + 1
    return ToolCall(f"m{call.n}", name, args)


class McpMaskTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def episode(self, cfg, script, mode="remove"):
        with mcp_config.load(conf(mode), cfg, request_timeout_s=5) as loaded:
            agent = Agent(ScriptedModel(script), self.ws, cfg, catalog=loaded.tools)
            before = json.dumps(agent.registry.get("fake__fail").schema.render(True), sort_keys=True)
            res = agent.run("t")
            return agent, res, [m.content for m in res.messages if m.role == "tool"], before

    def test_removed_tool_masked_with_same_bytes(self):
        script = [[call("fake__unlock")], [call("fake__fail")], [call("finish", summary="x")]]
        agent, _, outs, before = self.episode(HarnessConfig.full(), script)
        t = agent.registry.get("fake__fail")
        self.assertTrue(t.masked)
        self.assertEqual(json.dumps(t.schema.render(True), sort_keys=True), before)
        self.assertIn("still listed so the prompt cache holds", outs[0])
        self.assertIn("no longer offered by MCP server fake", outs[1])
        self.assertNotIn("disk is full", outs[1])  # the server was not called

    def test_flag_off_deletes(self):
        script = [[call("fake__unlock")], [call("fake__fail")], [call("finish", summary="x")]]
        agent, _, outs, _ = self.episode(HarnessConfig.full().without("mcp_mask_removed_tools"), script)
        self.assertIsNone(agent.registry.get("fake__fail"))
        self.assertIn("removed fake__fail.", outs[0])
        self.assertIn("Unknown tool", outs[1])

    def test_tool_brought_back_is_restored(self):
        script = [[call("fake__unlock")], [call("fake__relock")], [call("fake__fail")], [call("finish", summary="x")]]
        agent, res, outs, _ = self.episode(HarnessConfig.full(), script)
        self.assertFalse(agent.registry.get("fake__fail").masked)
        self.assertIn("added fake__fail", outs[1])
        self.assertIn("disk is full", outs[2])  # reached the server again
        self.assertEqual(res.stats.get("mcp_refreshes"), 2)

    def test_cap_zero_deletes(self):
        base = HarnessConfig.full()
        cfg = replace(base, extra={**base.extra, "mcp_mask.max_masked": 0})
        agent, _, _, _ = self.episode(cfg, [[call("fake__unlock")], [call("finish", summary="x")]])
        self.assertIsNone(agent.registry.get("fake__fail"))

    def test_unloaded_deferred_tool_is_dropped(self):
        cfg = replace(HarnessConfig.full(), tool_search_threshold=2)
        with mcp_config.load(conf(), cfg, request_timeout_s=5) as loaded:
            agent = Agent(ScriptedModel([[call("finish", summary="x")]]), self.ws, cfg, catalog=loaded.tools)
            self.assertTrue(agent.has_catalog)
            agent.task_prompt = "t"
            for m in agent.middleware:
                m.on_start(agent)
            agent.execute_raw("fake__unlock", {})
            agent._execute_call(call("read_file", path="."))
            self.assertIsNone(agent.registry.get("fake__fail"))  # never in the prompt, so nothing to keep

    def test_bench_remove_only_rebills_nothing(self):
        on = mcp_cache.episode("remove", HarnessConfig.full(), pre=2, post=2)
        off = mcp_cache.episode("remove", HarnessConfig.full().without("mcp_mask_removed_tools"), pre=2, post=2)
        self.assertEqual(on["rewritten"], 0)
        self.assertGreater(off["rewritten"], 0)
        self.assertLess(on["cost"], off["cost"])


if __name__ == "__main__":
    unittest.main()
