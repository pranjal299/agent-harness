"""MCP list and read cache hints, SEP-2549 ttlMs / cacheScope (tools round 39)."""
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
from harness.tools.mcp import MCPError
from harness.types import ToolCall

SERVER = str(Path(__file__).parent / "fixtures" / "fake_mcp_ttl.py")


class McpTtlTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.log = self.ws / "requests.log"

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def conf(self, **env):
        env = {"FAKE_LOG": str(self.log), **{k: str(v) for k, v in env.items()}}
        return {"mcpServers": {"s": {"command": sys.executable, "args": [SERVER], "env": env}}}

    def cfg(self, on=True, **extra):
        base = HarnessConfig.full() if on else HarnessConfig.full().without("mcp_list_ttl")
        return replace(base, extra={**base.extra, **extra})

    def asked(self, prefix):
        lines = self.log.read_text().splitlines() if self.log.exists() else []
        return [ln for ln in lines if ln.startswith(prefix)]

    def agent(self, loaded, cfg):
        a = Agent(ScriptedModel([]), self.ws, cfg, catalog=loaded.tools)
        a.task_prompt = "t"
        return a

    def call(self, a, name, **args):
        return str(a._execute_call(ToolCall("c", name, args))[1])

    # ------------------------------------------------------------ list reuse
    def test_server_without_ttl_is_asked_every_time(self):
        with mcp_config.load(self.conf(), self.cfg(), request_timeout_s=5) as loaded:
            c = loaded.clients["s"]
            c.list_tools()
            self.assertEqual(len(self.asked("tools/list")), 6)  # 3 pages at load, 3 again
            self.assertEqual(c.counters["list_hits"], 0)
            self.assertFalse(c.tools_stale())

    def test_fresh_list_is_reused(self):
        with mcp_config.load(self.conf(FAKE_TTL_MS=60000), self.cfg(), request_timeout_s=5) as loaded:
            c = loaded.clients["s"]
            self.assertEqual(len(c.list_tools()), 6)
            self.assertEqual(len(self.asked("tools/list")), 3)
            self.assertEqual(c.counters["list_hits"], 3)
            self.assertFalse(c.tools_stale())

    def test_flag_off_ignores_hints(self):
        with mcp_config.load(self.conf(FAKE_TTL_MS=60000), self.cfg(on=False), request_timeout_s=5) as loaded:
            loaded.clients["s"].list_tools()
            self.assertEqual(len(self.asked("tools/list")), 6)

    def test_each_page_has_its_own_ttl(self):
        with mcp_config.load(self.conf(FAKE_TTL_MS="60000,0,60000"), self.cfg(), request_timeout_s=5) as loaded:
            c = loaded.clients["s"]
            c.list_tools()
            self.assertEqual(self.asked("tools/list"), ["tools/list", "tools/list 0:1", "tools/list 0:2", "tools/list 0:1"])
            self.assertIsNone(c.tools_fresh_until)  # a page with ttl 0: no re-list on expiry, notices only

    def test_negative_ttl_counts_as_zero(self):
        with mcp_config.load(self.conf(FAKE_TTL_MS="neg"), self.cfg(), request_timeout_s=5) as loaded:
            c = loaded.clients["s"]
            c.list_tools()
            self.assertEqual(len(self.asked("tools/list")), 6)
            self.assertFalse(c.tools_stale())

    def test_huge_ttl_is_capped(self):
        cfg = self.cfg(**{"mcp_list_ttl.max_s": 0.2})
        with mcp_config.load(self.conf(FAKE_TTL_MS=10 ** 9), cfg, request_timeout_s=5) as loaded:
            c = loaded.clients["s"]
            self.assertGreater(c.counters["ttl_clamped"], 0)
            time.sleep(0.3)
            self.assertTrue(c.tools_stale())
            c.list_tools()
            self.assertEqual(len(self.asked("tools/list")), 6)

    def test_scopes(self):
        with mcp_config.load(self.conf(FAKE_TTL_MS=60000, FAKE_SCOPE="private"), self.cfg(), request_timeout_s=5) as loaded:
            loaded.clients["s"].list_tools()
            self.assertEqual(len(self.asked("tools/list")), 3)  # this cache is one user's: private is fine
        self.log.unlink()
        with mcp_config.load(self.conf(FAKE_TTL_MS=60000, FAKE_SCOPE="shared"), self.cfg(), request_timeout_s=5) as loaded:
            loaded.clients["s"].list_tools()
            self.assertEqual(len(self.asked("tools/list")), 6)  # an unknown scope is not kept

    # ------------------------------------------------------- invalidation
    def test_change_notice_drops_fresh_list(self):
        conf = self.conf(FAKE_TTL_MS=60000, FAKE_LISTCHANGED=1)
        with mcp_config.load(conf, self.cfg(), request_timeout_s=5) as loaded:
            a = self.agent(loaded, self.cfg())
            self.call(a, "s__add_tool")
            self.assertIsNotNone(a.registry.get("s__extra"))
            self.assertEqual(a.stats.get("mcp_refreshes"), 1)
            self.assertFalse(a.stats.get("mcp_ttl_relists"))

    def test_expired_list_is_relisted_without_notices(self):
        with mcp_config.load(self.conf(FAKE_TTL_MS=300), self.cfg(), request_timeout_s=5) as loaded:
            a = self.agent(loaded, self.cfg())
            self.call(a, "s__add_tool")
            self.assertIsNone(a.registry.get("s__extra"))  # still fresh: not asked again
            time.sleep(0.35)
            self.call(a, "s__ping")
            self.assertIsNotNone(a.registry.get("s__extra"))
            self.assertEqual(a.stats.get("mcp_ttl_relists"), 1)
            notes = [n for m in a.middleware if type(m).__name__ == "McpToolRefresh" for n in m.notes]
            self.assertIn("added s__extra", " ".join(notes))

    def test_expired_list_without_flag_never_sees_new_tool(self):
        cfg = self.cfg(on=False)
        with mcp_config.load(self.conf(FAKE_TTL_MS=300), cfg, request_timeout_s=5) as loaded:
            a = self.agent(loaded, cfg)
            self.call(a, "s__add_tool")
            time.sleep(0.35)
            self.call(a, "s__ping")
            self.assertIsNone(a.registry.get("s__extra"))

    def test_unknown_tool_error_drops_list(self):
        with mcp_config.load(self.conf(FAKE_TTL_MS=60000), self.cfg(), request_timeout_s=5) as loaded:
            a = self.agent(loaded, self.cfg())
            self.call(a, "s__drop_ping")
            out = self.call(a, "s__ping")
            self.assertIn("Unknown tool", out)
            self.assertTrue(a.registry.get("s__ping").masked)  # re-listed after the error

    def test_invalid_cursor_starts_over(self):
        with mcp_config.load(self.conf(FAKE_TTL_MS="60000,0,0"), self.cfg(), request_timeout_s=5) as loaded:
            c = loaded.clients["s"]
            c.call_tool("rotate", {})
            self.assertEqual(len(c.list_tools()), 6)
            self.assertIn("tools/list 1:1", self.asked("tools/list"))

    def test_resource_update_drops_read(self):
        with mcp_config.load(self.conf(FAKE_RES_TTL_MS=60000), self.cfg(), request_timeout_s=5) as loaded:
            c = loaded.clients["s"]
            self.assertEqual(c.read_resource("docs://a")[0]["text"], "version 1")
            c.read_resource("docs://a")
            c.read_resource("docs://b")
            self.assertEqual(len(self.asked("resources/read")), 2)
            c.call_tool("edit_doc", {})
            self.assertEqual(c.read_resource("docs://a")[0]["text"], "version 2")
            c.read_resource("docs://b")  # another URI keeps its copy
            self.assertEqual(self.asked("resources/read"), ["resources/read docs://a", "resources/read docs://b",
                                                            "resources/read docs://a"])

    def test_resource_list_reused(self):
        with mcp_config.load(self.conf(FAKE_RES_TTL_MS=60000), self.cfg(), request_timeout_s=5) as loaded:
            a = self.agent(loaded, self.cfg())
            for _ in range(3):
                self.assertIn("docs://a", self.call(a, "mcp_list_resources"))
            self.assertEqual(len(self.asked("resources/list")), 1)

    # ------------------------------------------------------------- outages
    def test_stale_copy_stands_in_when_server_stops_answering(self):
        with mcp_config.load(self.conf(FAKE_RES_TTL_MS=0), self.cfg(), request_timeout_s=0.4) as loaded:
            c = loaded.clients["s"]
            c.read_resource("docs://a")
            c.call_tool("stall", {})
            self.assertEqual(c.read_resource("docs://a")[0]["text"], "version 1")
            self.assertEqual(c.counters["list_stale_served"], 1)
            n = len(self.asked("resources/read"))
            c.read_resource("docs://a")  # backing off: not asked again straight away
            self.assertEqual(len(self.asked("resources/read")), n)

    def test_without_ttl_an_outage_is_an_error(self):
        with mcp_config.load(self.conf(), self.cfg(), request_timeout_s=0.4) as loaded:
            c = loaded.clients["s"]
            c.read_resource("docs://a")
            c.call_tool("stall", {})
            with self.assertRaises(MCPError):
                c.read_resource("docs://a")

    def test_server_error_is_not_hidden_by_stale_copy(self):
        with mcp_config.load(self.conf(FAKE_RES_TTL_MS=0), self.cfg(), request_timeout_s=5) as loaded:
            c = loaded.clients["s"]
            with self.assertRaises(MCPError) as e:
                c.read_resource("docs://missing")
            self.assertEqual(e.exception.code, -32002)

    def test_change_during_fetch_is_not_cached(self):
        with mcp_config.load(self.conf(FAKE_RES_TTL_MS=60000), self.cfg(), request_timeout_s=5) as loaded:
            c = loaded.clients["s"]
            real = c.request

            def racing(method, params=None, **kw):
                res = real(method, params, **kw)
                c.invalidate("read", "docs://a")  # the notice lands while this answer is in flight
                return res

            c.request = racing
            c.read_resource("docs://a")
            c.request = real
            c.read_resource("docs://a")
            self.assertEqual(len(self.asked("resources/read")), 2)


if __name__ == "__main__":
    unittest.main()
