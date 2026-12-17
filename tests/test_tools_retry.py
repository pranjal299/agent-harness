"""Harness-owned retry of temporary failures in external tools (tools round 65)."""
import itertools
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config
from harness.tools import retry as r
from harness.tools.base import Tool, ToolError, ToolSchema
from harness.types import ToolCall

FLAKY = str(Path(__file__).parent / "fixtures" / "fake_mcp_flaky.py")
_ids = itertools.count()


def flaky_tool(name, fails, message="503 Service Unavailable", read_only=True, as_result=False):
    state = {"n": 0}

    def fn(ctx, args):
        state["n"] += 1
        if state["n"] <= fails:
            if as_result:
                return f"GET https://api.example.com/x -> 503 (text/plain)\n\n{message}"
            raise ToolError(message, "Try again.")
        return "GET https://api.example.com/x -> 200\n\nok" if as_result else f"ok after {state['n']}"
    t = Tool(ToolSchema(name, "test tool", {"type": "object", "properties": {}}), fn, read_only=read_only)
    t.external = True
    return t, state


class HelpersTest(unittest.TestCase):
    def test_classify(self):
        for s in ("HTTP 503 Service Unavailable", "rate limit exceeded", "Too Many Requests", "connection reset by peer",
                  "Temporary failure in name resolution", "model is overloaded, try again later"):
            self.assertTrue(r.is_transient(s), s)
        for s in ("file not found", "invalid argument: sku", "permission denied", "the call may or may not have "
                  "taken effect: connection reset", "unknown sku"):
            self.assertFalse(r.is_transient(s), s)
        self.assertFalse(r.is_transient("request timed out"))
        self.assertTrue(r.is_transient("request timed out", timeouts=True))

    def test_retry_after(self):
        self.assertEqual(r.retry_after("Retry-After: 3"), 3.0)
        self.assertEqual(r.retry_after("try again in 250ms"), 0.25)
        self.assertIsNone(r.retry_after("503"))


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)

    def agent(self, tools, cfg=None):
        a = Agent(ScriptedModel([]), self.ws, cfg or HarnessConfig.full(), clock=SimClock())
        for t in tools:
            a.registry.add(t)
        return a

    def run_call(self, a, name, **args):
        return a._execute_call(ToolCall(f"r{next(_ids)}", name, args))

    def test_read_only_retried_until_success(self):
        t, st = flaky_tool("ext_get", 2)
        a = self.agent([t])
        _, out, err = self.run_call(a, "ext_get")
        self.assertFalse(err, out)
        self.assertIn("ok after 3", out)
        self.assertIn("succeeded after 2 retries", out)
        self.assertEqual(a.clock.now(), 3.0)  # 1 s + 2 s backoff, on the simulated clock
        self.assertEqual(a.stats["transient_retries"], 2)

    def test_exhausted_names_the_call(self):
        t, st = flaky_tool("ext_get", 9)
        a = self.agent([t])
        _, out, err = self.run_call(a, "ext_get")
        self.assertTrue(err)
        self.assertEqual(st["n"], 3)
        self.assertIn("sent it 3 times", out)
        self.assertIn("Call ext_get({}) again later", out)

    def test_write_tool_not_resent(self):
        t, st = flaky_tool("ext_post", 1, read_only=False)
        a = self.agent([t])
        _, out, err = self.run_call(a, "ext_post")
        self.assertTrue(err)
        self.assertEqual(st["n"], 1)
        self.assertIn("did not send it again", out)
        self.assertIn("call ext_post({}) again", out)

    def test_permanent_error_untouched(self):
        t, st = flaky_tool("ext_get", 1, message="unknown sku")
        a = self.agent([t])
        _, out, err = self.run_call(a, "ext_get")
        self.assertTrue(err)
        self.assertEqual(st["n"], 1)
        self.assertNotIn("[harness]", out)

    def test_status_line_result_is_retried(self):
        t, st = flaky_tool("http_get", 1, as_result=True)
        a = self.agent([t])
        _, out, err = self.run_call(a, "http_get")
        self.assertIn("-> 200", out)
        self.assertEqual(st["n"], 2)

    def test_long_retry_after_not_waited(self):
        t, st = flaky_tool("ext_get", 1, message="429 Too Many Requests, retry after 60 seconds")
        a = self.agent([t])
        _, out, err = self.run_call(a, "ext_get")
        self.assertEqual(st["n"], 1)
        self.assertIn("asks for a 60 s wait", out)
        self.assertEqual(a.clock.now(), 0.0)

    def test_builtin_tools_not_wrapped_and_flag_off(self):
        t, st = flaky_tool("ext_get", 1)
        a = self.agent([t], HarnessConfig.full().without("tool_transient_retry"))
        _, out, err = self.run_call(a, "ext_get")
        self.assertTrue(err)
        self.assertEqual(st["n"], 1)
        a2 = self.agent([])
        self.assertFalse(hasattr(a2.registry.get("read_file"), "_retry_owner"))


class McpTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)
        self.log = self.ws / "post.log"

    def run_with(self, script, cfg=None):
        conf = {"mcpServers": {"shop": {"command": sys.executable, "args": [FLAKY], "trusted": True,
                                        "env": {"FLAKY_LOG": str(self.log)}}}}
        cfg = cfg or HarnessConfig.full()
        with mcp_config.load(conf, cfg, request_timeout_s=5) as loaded:
            agent = Agent(ScriptedModel(script + [[ToolCall("f", "finish", {"summary": "x"})]]), self.ws, cfg,
                          catalog=loaded.tools, clock=SimClock())
            res = agent.run("check things")
        return [m.content for m in res.messages if m.role == "tool"], res

    def test_mcp_read_retried_write_not(self):
        outs, res = self.run_with([[ToolCall("a", "shop__price", {"sku": "A1"})],
                                   [ToolCall("b", "shop__post", {"line": "hello"})]])
        self.assertIn("A1: $19.99", outs[0])
        self.assertIn("succeeded after 1 retry", outs[0])
        self.assertLess(outs[0].index("</untrusted-data>") if "</untrusted-data>" in outs[0] else -1,
                        outs[0].index("succeeded after"))
        self.assertIn("did not send it again", outs[1])
        self.assertEqual(self.log.read_text().splitlines(), ["hello"])

    def test_mcp_off(self):
        outs, _ = self.run_with([[ToolCall("a", "shop__price", {"sku": "A1"})]],
                                HarnessConfig.full().without("tool_transient_retry"))
        self.assertIn("503", outs[0])
        self.assertNotIn("$19.99", outs[0])


if __name__ == "__main__":
    unittest.main()
