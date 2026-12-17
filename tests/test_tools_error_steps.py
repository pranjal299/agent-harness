"""Next steps on MCP sign-in and access errors (tools round 72, mcp_error_next_step)."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config
from harness.tools.error_steps import is_access, is_signin, kinds
from harness.types import ToolCall

SERVER = str(Path(__file__).parent / "fixtures" / "fake_mcp_auth.py")


class ErrorStepsTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def run_calls(self, calls, cfg=None, catalog_threshold=None, **env):
        cfg = cfg or HarnessConfig.full()
        if catalog_threshold is not None:
            from dataclasses import replace
            cfg = replace(cfg, tool_search_threshold=catalog_threshold)
        conf = {"mcpServers": {"shop": {"command": sys.executable, "args": [SERVER], "trusted": True, "env": env}}}
        with mcp_config.load(conf, cfg, request_timeout_s=5) as loaded:
            a = Agent(ScriptedModel([]), self.ws, cfg, catalog=loaded.tools)
            outs = [str(a._execute_call(c)[1]) for c in calls]
        return outs, a.stats

    def test_expired_names_login(self):
        outs, st = self.run_calls([ToolCall("a", "shop__orders", {})])
        self.assertIn("Call shop__login first, then call shop__orders again.", outs[0])
        self.assertEqual(st.get("error_steps_named"), 1)

    def test_following_the_step_works(self):
        outs, _ = self.run_calls([ToolCall("a", "shop__orders", {}), ToolCall("b", "shop__login", {}),
                                  ToolCall("c", "shop__orders", {})])
        self.assertIn("3 open orders", outs[2])

    def test_no_login_tool_says_so(self):
        outs, st = self.run_calls([ToolCall("a", "shop__orders", {})], AUTH_TOOLS="orders,login_history")
        self.assertIn("has no sign-in tool", outs[0])
        self.assertNotIn("login_history", outs[0])
        self.assertIsNone(st.get("error_steps_named"))

    def test_permission_names_access_tool(self):
        outs, _ = self.run_calls([ToolCall("a", "shop__report", {})])
        self.assertIn("Call shop__request_access to ask for it", outs[0])

    def test_permission_without_tool(self):
        outs, _ = self.run_calls([ToolCall("a", "shop__report", {})], AUTH_TOOLS="report,login")
        self.assertIn("lacks access", outs[0])
        self.assertIn("go on without it", outs[0])
        self.assertNotIn("shop__login", outs[0])

    def test_terminal_command_in_error(self):
        outs, st = self.run_calls([ToolCall("a", "shop__orders", {})],
                                  AUTH_MESSAGE="Token expired. Please run: npx shop-mcp --auth")
        self.assertIn("Call shop__login first", outs[0])
        self.assertIn("Do not run or open it", outs[0])
        self.assertEqual(st.get("error_steps_outside"), 1)

    def test_json_rpc_error(self):
        outs, _ = self.run_calls([ToolCall("a", "shop__orders", {})], AUTH_RPC="1")
        self.assertIn("Call shop__login first", outs[0])

    def test_inside_run_code(self):
        outs, _ = self.run_calls([ToolCall("a", "run_code", {"code": "print(tools.shop__orders())"})])
        self.assertIn("Call shop__login first", outs[0])

    def test_deferred_login_through_call_tool(self):
        outs, _ = self.run_calls([ToolCall("s", "search_tools", {"query": "orders"}),
                                  ToolCall("a", "call_tool", {"name": "shop__orders", "arguments": {}})],
                                 catalog_threshold=1)
        self.assertIn("Find shop__login with search_tools and call it first", outs[1])

    def test_unrelated_error_untouched(self):
        outs, _ = self.run_calls([ToolCall("a", "shop__orders", {})], AUTH_MESSAGE="order database is empty")
        self.assertNotIn("[harness] Next step", outs[0])

    def test_flag_off(self):
        outs, _ = self.run_calls([ToolCall("a", "shop__orders", {})],
                                 cfg=HarnessConfig.full().without("mcp_error_next_step"))
        self.assertNotIn("[harness] Next step", outs[0])

    def test_name_matching(self):
        for n in ["login", "Login", "sign_in", "signIn", "authenticate", "reauth", "refresh_token", "log_in",
                  "connect_account", "re_authenticate"]:
            self.assertTrue(is_signin(n), n)
        for n in ["login_history", "get_auth_url", "list_logins", "auth_status", "logout", "refresh_cache",
                  "connect_db", "authors", "audit_logins"]:
            self.assertFalse(is_signin(n), n)
        for n in ["request_access", "requestAccess", "grant_access", "request_scope", "ask_permission"]:
            self.assertTrue(is_access(n), n)
        for n in ["access_log", "list_permissions", "get_access", "request_refund"]:
            self.assertFalse(is_access(n), n)

    def test_kinds(self):
        self.assertEqual(kinds("HTTP 401 Unauthorized"), ["auth"])
        self.assertEqual(kinds("Error: 403 Forbidden"), ["permission"])
        self.assertEqual(kinds("You are not authorized to delete this repo"), ["permission"])
        self.assertEqual(kinds("invalid_grant: refresh token revoked"), ["auth"])
        self.assertEqual(kinds("Open https://x.example/settings to finish"), ["outside"])
        self.assertEqual(kinds("Invalid argument 'sku'"), [])
        self.assertEqual(kinds("429 Too Many Requests"), [])


if __name__ == "__main__":
    unittest.main()
