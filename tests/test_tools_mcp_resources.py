"""MCP resources as tools (tools round 20)."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config
from harness.types import ToolCall

SERVER = str(Path(__file__).parent / "fixtures" / "fake_mcp_server.py")


def conf(*names, resources=True):
    env = {"FAKE_RESOURCES": "1"} if resources else {}
    return {"mcpServers": {n: {"command": sys.executable, "args": [SERVER], "env": env} for n in names}}


class McpResourcesTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def call(self, agent, name, **args):
        return str(agent._execute_call(ToolCall("c", name, args))[1])

    def test_list_pages_and_templates(self):
        with mcp_config.load(conf("docs"), HarnessConfig.full(), request_timeout_s=5) as loaded:
            a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full(), catalog=loaded.tools)
            out = self.call(a, "mcp_list_resources")
            self.assertIn("docs://schema", out)
            self.assertIn("template docs://page/{n}", out)
            self.assertIn("cursor='4'", out)
            more = self.call(a, "mcp_list_resources", server="docs", cursor="4")
            self.assertIn("docs://page/3", more)
            self.assertNotIn("docs://schema", more)

    def test_read_text_and_binary(self):
        with mcp_config.load(conf("docs"), HarnessConfig.full(), request_timeout_s=5) as loaded:
            a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full(), catalog=loaded.tools)
            self.assertIn("total_cents INTEGER", self.call(a, "mcp_read_resource", uri="docs://schema"))
            self.assertIn("[binary image/png", self.call(a, "mcp_read_resource", uri="docs://logo"))
            self.assertIn("Could not read", self.call(a, "mcp_read_resource", uri="docs://nope"))
            self.assertEqual(a.stats.get("mcp_resource_reads"), 2)

    def test_two_servers_need_a_name_until_listed(self):
        with mcp_config.load(conf("a", "b"), HarnessConfig.full(), request_timeout_s=5) as loaded:
            a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full(), catalog=loaded.tools)
            self.assertIn("say which one", self.call(a, "mcp_read_resource", uri="docs://schema"))
            self.assertIn("total_cents", self.call(a, "mcp_read_resource", uri="docs://schema", server="b"))
            self.call(a, "mcp_list_resources", server="a")
            self.assertIn("total_cents", self.call(a, "mcp_read_resource", uri="docs://schema"))

    def test_no_tools_without_resources_or_flag(self):
        with mcp_config.load(conf("plain", resources=False), HarnessConfig.full(), request_timeout_s=5) as loaded:
            a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full(), catalog=loaded.tools)
            self.assertIsNone(a.registry.get("mcp_read_resource"))
        cfg = HarnessConfig.full().without("mcp_resources")
        with mcp_config.load(conf("docs"), cfg, request_timeout_s=5) as loaded:
            a = Agent(ScriptedModel([]), self.ws, cfg, catalog=loaded.tools)
            self.assertIsNone(a.registry.get("mcp_read_resource"))

    def test_resource_tools_are_external_and_read_only(self):
        with mcp_config.load(conf("docs"), HarnessConfig.full(), request_timeout_s=5) as loaded:
            a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full(), catalog=loaded.tools)
            for n in ("mcp_list_resources", "mcp_read_resource"):
                t = a.registry.get(n)
                self.assertTrue(t.read_only and getattr(t, "external", False))


if __name__ == "__main__":
    unittest.main()
