"""MCP tools/list_changed handling (tools round 13)."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config
from harness.types import ToolCall

HERE = Path(__file__).parent
SERVER = str(HERE / "fixtures" / "fake_mcp_server.py")
CONF = {"mcpServers": {"fake": {"command": sys.executable, "args": [SERVER], "env": {"FAKE_LIST_CHANGED": "1"}}}}


def call(name, **args):
    call.n = getattr(call, "n", 0) + 1
    return ToolCall(f"c{call.n}", name, args)


class McpRefreshTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def run_agent(self, cfg):
        with mcp_config.load(CONF, cfg, request_timeout_s=5) as loaded:
            names = {t.name for t in loaded.tools}
            self.assertEqual(names, {"fake__add", "fake__fail", "fake__big", "fake__unlock"})
            script = [[call("fake__unlock")], [call("fake__times3", x=4)], [call("finish", summary="x")]]
            agent = Agent(ScriptedModel(script), self.ws, cfg, catalog=loaded.tools)
            res = agent.run("unlock, then triple 4")
            outs = [m.content for m in res.messages if m.role == "tool"]
            return agent, res, outs

    def test_new_tools_added_and_announced(self):
        agent, res, outs = self.run_agent(HarnessConfig.full())
        self.assertIn("changed its tools", outs[0])
        self.assertIn("added fake__times3", outs[0])
        self.assertIn("removed fake__fail", outs[0])
        self.assertIn("updated fake__big", outs[0])
        self.assertIn("12", outs[1])
        self.assertIsNone(agent.registry.get("fake__fail"))
        self.assertEqual(agent.registry.get("fake__big").schema.description, "Returns n numbered lines of text.")
        self.assertEqual(res.stats.get("mcp_refreshes"), 1)
        # the new tool went through the same trust step: no readOnlyHint, so not read-only
        self.assertFalse(agent.registry.get("fake__times3").read_only)
        # and the effect ledger covers it like the tools that were there from the start
        self.assertTrue(hasattr(agent.registry.get("fake__times3"), "_ledger_orig"))

    def test_deferred_catalog_finds_new_tool(self):
        from dataclasses import replace
        cfg = replace(HarnessConfig.full(), tool_search_threshold=2)
        with mcp_config.load(CONF, cfg, request_timeout_s=5) as loaded:
            agent = Agent(ScriptedModel([[call("finish", summary="x")]]), self.ws, cfg, catalog=loaded.tools)
            self.assertTrue(agent.has_catalog)
            agent.task_prompt = "t"
            for m in agent.middleware:
                m.on_start(agent)
            agent.execute_raw("fake__unlock", {})
            agent._execute_call(call("read_file", path="."))  # any call: the refresh runs after it
            self.assertTrue(agent.registry.get("fake__times3").deferred)
            _, out, _ = agent._execute_call(call("search_tools", query="multiply an integer by three"))
            self.assertIn("fake__times3", out)

    def test_flag_off_keeps_stale_list(self):
        agent, _, outs = self.run_agent(HarnessConfig.full().without("mcp_list_changed"))
        self.assertNotIn("changed its tools", outs[0])
        self.assertIn("Unknown tool", outs[1])
        self.assertIsNotNone(agent.registry.get("fake__fail"))


if __name__ == "__main__":
    unittest.main()
