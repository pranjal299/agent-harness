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


def board_tools(fails, lands, message="503 Service Unavailable"):
    """A write tool that posts to a board (failing `fails` times; `lands` says whether a failed post still
    lands) and a read-only check tool that reads the board."""
    board, state = [], {"n": 0}

    def post(ctx, args):
        state["n"] += 1
        failing = state["n"] <= fails
        if not failing or lands:
            board.append(args["line"])
        if failing:
            raise ToolError(message, "Try again.")
        return "posted"
    sch = {"type": "object", "properties": {"line": {"type": "string"}}, "required": ["line"]}
    w = Tool(ToolSchema("ext_post", "post a line", sch), post, read_only=False)
    w.external = True
    c = Tool(ToolSchema("ext_board", "read the board", {"type": "object", "properties": {}}),
             lambda ctx, args: "\n".join(board) or "(empty)", read_only=True)
    return w, c, board, state


CHECK = {"tool": "ext_post", "check": "ext_board", "expect": "{line}", "resend": True}


class VerifyTest(AgentTest):
    def _cfg(self, checks):
        cfg = HarnessConfig.full()
        cfg.extra["tool_verify_retry.checks"] = list(checks)
        return cfg

    def test_landed_reported_not_resent(self):
        w, c, board, st = board_tools(1, lands=True)
        a = self.agent([w, c], self._cfg([CHECK]))
        _, out, err = self.run_call(a, "ext_post", line="hi")
        self.assertFalse(err, out)
        self.assertIn("shows it took effect", out)
        self.assertEqual(board, ["hi"])
        self.assertEqual(st["n"], 1)
        self.assertEqual(a.stats["verify_landed"], 1)

    def test_absent_resent_once(self):
        w, c, board, st = board_tools(1, lands=False)
        a = self.agent([w, c], self._cfg([CHECK]))
        _, out, err = self.run_call(a, "ext_post", line="hi")
        self.assertFalse(err, out)
        self.assertEqual(board, ["hi"])
        self.assertEqual(st["n"], 2)
        self.assertIn("succeeded after 1 retry", out)

    def test_absent_twice_gives_back(self):
        w, c, board, st = board_tools(5, lands=False)
        a = self.agent([w, c], self._cfg([CHECK]))
        _, out, err = self.run_call(a, "ext_post", line="hi")
        self.assertTrue(err)
        self.assertEqual(st["n"], 2)
        self.assertEqual(board, [])
        self.assertIn("did not take effect", out)
        self.assertIn("again later", out)

    def test_no_resend_option(self):
        w, c, board, st = board_tools(1, lands=False)
        a = self.agent([w, c], self._cfg([dict(CHECK, resend=False)]))
        _, out, err = self.run_call(a, "ext_post", line="hi")
        self.assertTrue(err)
        self.assertEqual(st["n"], 1)
        self.assertIn("did not take effect. Call ext_post", out)

    def test_ambiguous_error_checked(self):
        w, c, board, st = board_tools(1, lands=True, message="connection lost; the call may or may not have taken "
                                                             "effect")
        a = self.agent([w, c], self._cfg([CHECK]))
        _, out, err = self.run_call(a, "ext_post", line="hi")
        self.assertIn("shows it took effect", out)
        self.assertEqual(st["n"], 1)

    def test_check_must_be_read_only(self):
        w, c, board, st = board_tools(1, lands=False)
        c.read_only = False
        a = self.agent([w, c], self._cfg([CHECK]))
        _, out, err = self.run_call(a, "ext_post", line="hi")
        self.assertIn("did not send it again", out)  # falls back to round 65 note
        self.assertEqual(st["n"], 1)

    def test_flag_off_keeps_round65(self):
        w, c, board, st = board_tools(1, lands=False)
        cfg = self._cfg([CHECK]).without("tool_verify_retry")
        cfg.extra["tool_verify_retry.checks"] = [CHECK]
        a = self.agent([w, c], cfg)
        _, out, err = self.run_call(a, "ext_post", line="hi")
        self.assertIn("did not send it again", out)
        self.assertEqual(st["n"], 1)


class McpTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)
        self.log = self.ws / "post.log"

    def run_with(self, script, cfg=None, env=None, spec=None):
        conf = {"mcpServers": {"shop": {"command": sys.executable, "args": [FLAKY], "trusted": True,
                                        "env": {"FLAKY_LOG": str(self.log), **(env or {})}, **(spec or {})}}}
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

    def test_mcp_write_verified(self):
        cfg = HarnessConfig.full()
        cfg.extra["tool_verify_retry.checks"] = [{"tool": "shop__post", "check": "shop__log", "expect": "{line}",
                                                  "resend": True}]
        plan = '{"post:landed": [1, true], "post:lost": [1, false]}'
        outs, _ = self.run_with([[ToolCall("a", "shop__post", {"line": "landed"})],
                                 [ToolCall("b", "shop__post", {"line": "lost"})]], cfg, {"FLAKY_PLAN": plan})
        self.assertIn("shows it took effect", outs[0])
        self.assertIn("succeeded after 1 retry", outs[1])
        self.assertEqual(self.log.read_text().splitlines(), ["landed", "lost"])

    # ---------- round 70: eventually consistent checks, pairs from server config ----------
    LAGGED = {"FLAKY_PLAN": '{"post:landed": [1, true]}', "FLAKY_LAG": "[0, 1]"}  # every line hidden 1 read

    def test_lagged_check_without_settle_duplicates(self):
        cfg = HarnessConfig.full()
        cfg.extra["tool_verify_retry.checks"] = [{"tool": "shop__post", "check": "shop__log", "expect": "{line}",
                                                  "resend": True}]
        self.run_with([[ToolCall("a", "shop__post", {"line": "landed"})]], cfg, self.LAGGED)
        self.assertEqual(self.log.read_text().splitlines(), ["landed", "landed"])  # the problem this round fixes

    def test_settle_finds_lagged_write(self):
        cfg = HarnessConfig.full()
        cfg.extra["tool_verify_retry.checks"] = [{"tool": "shop__post", "check": "shop__log", "expect": "{line}",
                                                  "resend": True, "settle_s": [1, 2]}]
        outs, res = self.run_with([[ToolCall("a", "shop__post", {"line": "landed"})]], cfg, self.LAGGED)
        self.assertIn("shows it took effect", outs[0])
        self.assertEqual(self.log.read_text().splitlines(), ["landed"])
        self.assertEqual(res.stats.get("verify_settled"), 1)
        self.assertEqual(res.stats.get("verify_rechecks"), 1)

    def test_settle_then_resend_when_really_absent(self):
        cfg = HarnessConfig.full()
        cfg.extra["tool_verify_retry.settle_s"] = 1  # the default for every check
        cfg.extra["tool_verify_retry.checks"] = [{"tool": "shop__post", "check": "shop__log", "expect": "{line}",
                                                  "resend": True}]
        outs, res = self.run_with([[ToolCall("a", "shop__post", {"line": "lost"})]], cfg,
                                  {"FLAKY_PLAN": '{"post:lost": [1, false]}'})
        self.assertIn("succeeded after 1 retry", outs[0])
        self.assertEqual(self.log.read_text().splitlines(), ["lost"])
        self.assertEqual(res.stats.get("verify_rechecks"), 1)
        self.assertNotIn("verify_settled", res.stats)

    def test_pairs_from_server_config(self):
        spec = {"verify": [{"tool": "post", "check": "log", "expect": "{line}", "resend": True, "settle_s": [1]},
                           {"tool": "post", "check": "post", "expect": "x"}]}  # second: check is not read-only
        conf = {"mcpServers": {"shop": {"command": sys.executable, "args": [FLAKY],
                                        "env": {"FLAKY_LOG": str(self.log)}, **spec}}}
        with mcp_config.load(conf, HarnessConfig.full(), request_timeout_s=5) as loaded:  # untrusted: hints ignored
            self.assertFalse(hasattr(next(t for t in loaded.tools if t.name == "shop__post"), "verify_check"))
        conf["mcpServers"]["shop"]["trusted"] = True
        with mcp_config.load(conf, HarnessConfig.full(), request_timeout_s=5) as loaded:
            post = next(t for t in loaded.tools if t.name == "shop__post")
            self.assertEqual(post.verify_check["check"], "shop__log")
            self.assertEqual(post.verify_check["tool"], "shop__post")
            self.assertTrue(any("dropped" in w for w in loaded.warnings))
        outs, _ = self.run_with([[ToolCall("a", "shop__post", {"line": "landed"})]], None, self.LAGGED, spec)
        self.assertIn("shows it took effect", outs[0])
        self.assertEqual(self.log.read_text().splitlines(), ["landed"])

    def test_settle_parsing(self):
        from harness.tools.retry import TransientRetry
        mw = TransientRetry.__new__(TransientRetry)
        mw.settle = ()
        self.assertEqual(mw._settle({"settle_s": 2}), [2.0])
        self.assertEqual(mw._settle({"settle_s": [1] * 9}), [1.0] * 5)
        self.assertEqual(mw._settle({"settle_s": ["x"]}), [])
        self.assertEqual(mw._settle({}), [])

    def test_mcp_off(self):
        outs, _ = self.run_with([[ToolCall("a", "shop__price", {"sku": "A1"})]],
                                HarnessConfig.full().without("tool_transient_retry"))
        self.assertIn("503", outs[0])
        self.assertNotIn("$19.99", outs[0])


if __name__ == "__main__":
    unittest.main()
