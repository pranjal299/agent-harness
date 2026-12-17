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
            self.assertEqual(names, {"fake__add", "fake__fail", "fake__big", "fake__unlock", "fake__relock"})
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
        self.assertTrue(agent.registry.get("fake__fail").masked)  # masked, not deleted (round 21)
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


class McpOutputSchemaTest(unittest.TestCase):
    CONF = {"mcpServers": {"fake": {"command": sys.executable, "args": [SERVER], "env": {"FAKE_STATS": "1"}}}}

    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def outputs(self, cfg):
        with mcp_config.load(self.CONF, cfg, request_timeout_s=5) as loaded:
            script = [[call("fake__stats", xs=[1, 2, 3])], [call("fake__stats", xs=[1], mode="bad")],
                      [call("finish", summary="x")]]
            res = Agent(ScriptedModel(script), self.ws, cfg, catalog=loaded.tools).run("t")
            return [m.content for m in res.messages if m.role == "tool"], res

    def test_mismatch_flagged(self):
        outs, res = self.outputs(HarnessConfig.full())
        self.assertNotIn("does not match", outs[0])
        self.assertIn("does not match the output schema", outs[1])
        self.assertEqual(res.stats.get("mcp_bad_output"), 1)

    def test_strict_and_off(self):
        cfg = HarnessConfig.full()
        cfg.extra["mcp_output_schema.strict"] = True
        outs, _ = self.outputs(cfg)
        self.assertIn("breaks its declared output schema", outs[1])
        outs, _ = self.outputs(HarnessConfig.full().without("mcp_output_schema"))
        self.assertNotIn("output schema", outs[1])

    def test_output_problem(self):
        from harness.tools.mcp import output_problem
        sch = {"type": "object", "properties": {"n": {"type": "integer"}}, "required": ["n"]}
        self.assertEqual(output_problem(sch, {"n": 2}), "")
        self.assertEqual(output_problem(sch, {}), "no structuredContent")
        self.assertTrue(output_problem(sch, {"n": "2"}))


class McpHttpListenTest(unittest.TestCase):
    def test_notice_between_requests_reaches_client(self):
        import time
        from tests.fixtures.fake_mcp_http import FakeMCPHTTP
        srv = FakeMCPHTTP()
        srv.get_stream = True
        self.addCleanup(srv.stop)
        with mcp_config.load({"mcpServers": {"web": {"url": srv.url}}}, HarnessConfig.full(), request_timeout_s=5) as loaded:
            c = loaded.clients["web"]
            for _ in range(100):
                if c.listening:
                    break
                time.sleep(0.02)
            self.assertTrue(c.listening)
            srv.push({"jsonrpc": "2.0", "method": "notifications/tools/list_changed"})
            self.assertTrue(c.tools_changed.wait(3))

    def test_no_stream_when_server_says_405_or_switch_off(self):
        import time
        from tests.fixtures.fake_mcp_http import FakeMCPHTTP
        srv = FakeMCPHTTP()
        self.addCleanup(srv.stop)
        with mcp_config.load({"mcpServers": {"web": {"url": srv.url}}}, HarnessConfig.full(), request_timeout_s=5) as loaded:
            time.sleep(0.2)
            self.assertFalse(loaded.clients["web"].listening)
            self.assertEqual(sum(1 for m, _, _ in srv.log if m == "GET"), 1)  # tried once, got 405, stopped
        cfg = HarnessConfig.full().without("mcp_list_changed")
        with mcp_config.load({"mcpServers": {"web": {"url": srv.url}}}, cfg, request_timeout_s=5):
            time.sleep(0.1)
        self.assertEqual(sum(1 for m, _, _ in srv.log if m == "GET"), 1)


if __name__ == "__main__":
    unittest.main()
