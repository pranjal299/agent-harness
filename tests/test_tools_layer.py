"""Mechanics tests for the tool layer: strict_schema, MCP adapter, tool search variants."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel, call
from harness.tools import search as ts
from harness.tools.base import Tool
from harness.tools.mcp import MCPClient
from harness.tools.schema import validate
from harness.types import ToolSchema

HERE = Path(__file__).parent


def ws() -> Path:
    return Path(tempfile.mkdtemp(prefix="hxt_"))


def outs(res) -> list[str]:
    return [m.content for m in res.messages if m.role == "tool"]


def _ok(ctx, args):
    return "ran with " + ",".join(f"{k}={args[k]}" for k in sorted(args))


def typed_tool(name="make_report"):
    return Tool(ToolSchema(name, "Make a report.", {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "format": {"type": "string", "enum": ["pdf", "html", "markdown"]},
            "pages": {"type": "integer", "minimum": 1},
            "sections": {"type": "array", "items": {"type": "object", "properties": {
                "heading": {"type": "string"}, "level": {"type": "integer"}}, "required": ["heading"]}},
        },
        "required": ["title", "format"]}, examples=[{"title": "Q3", "format": "pdf"}]), _ok)


class SchemaValidatorTests(unittest.TestCase):
    def test_reports_every_problem_with_fixes(self):
        schema = typed_tool().schema.parameters | {"additionalProperties": False}
        _, errs = validate({"titel": "x", "format": "pfd", "pages": 0,
                            "sections": [{"level": 1}]}, schema)
        text = "\n".join(f"{e.path} {e.message} {e.hint}" for e in errs)
        self.assertIn("did you mean 'title'", text)
        self.assertIn("did you mean 'pdf'", text)
        self.assertIn(">= 1", text)
        self.assertIn("sections[0].heading", text)
        self.assertGreaterEqual(len(errs), 5)

    def test_coercion(self):
        v, errs = validate({"title": "x", "format": "pdf", "pages": "3",
                            "sections": '[{"heading": "a"}]'}, typed_tool().schema.parameters)
        self.assertEqual(errs, [])
        self.assertEqual(v["pages"], 3)
        self.assertEqual(v["sections"], [{"heading": "a"}])


class StrictSchemaTests(unittest.TestCase):
    def run_agent(self, cfg, *calls):
        script = [[c] for c in calls] + [[call("finish", summary="x")]]
        a = Agent(ScriptedModel(script), ws(), cfg)
        a.registry.add(typed_tool())
        return a.run("t"), a

    def test_rejects_enum_and_unknown_before_running(self):
        res, a = self.run_agent(HarnessConfig.full(), call("make_report", title="x", format="pfd", pagse=2))
        o = outs(res)[0]
        self.assertTrue(o.startswith("Error: Invalid arguments for make_report; the tool was not run."))
        self.assertIn("did you mean 'pdf'", o)
        self.assertIn("pagse is not a known argument (did you mean 'pages'?", o)
        self.assertEqual(a.stats["schema_rejections"], 1)

    def test_unknown_without_close_match_is_dropped_with_note(self):
        res, _ = self.run_agent(HarnessConfig.full(), call("make_report", title="x", format="pdf", colour="red"))
        self.assertIn("ran with format=pdf,title=x", outs(res)[0])
        self.assertIn("has no argument(s) colour; they were ignored", outs(res)[0])
        cfg = HarnessConfig.full(extra={"strict_schema.unknown": "reject"})
        res, _ = self.run_agent(cfg, call("make_report", title="x", format="pdf", colour="red"))
        self.assertIn("colour is not a known argument", outs(res)[0])

    def test_off_lets_bad_enum_through(self):
        res, _ = self.run_agent(HarnessConfig.full().without("strict_schema"),
                                call("make_report", title="x", format="pfd"))
        self.assertIn("ran with format=pfd", outs(res)[0])

    def test_coerces_and_runs(self):
        res, _ = self.run_agent(HarnessConfig.full(), call("make_report", title="x", format="pdf", pages="4"))
        self.assertIn("pages=4", outs(res)[0])

    def test_hints_follow_actionable_errors(self):
        res, _ = self.run_agent(HarnessConfig.full().without("actionable_errors"),
                                call("make_report", title="x", format="pfd"))
        self.assertNotIn("did you mean", outs(res)[0])
        self.assertNotIn("Example", outs(res)[0])

    def test_validates_call_tool_arguments(self):
        cat = [typed_tool(f"billing_tool_{i}") for i in range(30)]
        script = [[call("search_tools", query="billing tool 3")],
                  [call("call_tool", name="billing_tool_3", arguments={"title": "x", "format": "docx"})],
                  [call("finish", summary="x")]]
        res = Agent(ScriptedModel(script), ws(), HarnessConfig.full(), catalog=cat).run("t")
        self.assertIn("allowed values: \"pdf\", \"html\", \"markdown\"", outs(res)[1])

    def test_malformed_json_is_left_to_core(self):
        from harness.types import ToolCall
        bad = ToolCall("c1", "make_report", {}, raw_args='{"title": "x", "format": "pdf",}')
        res, a = self.run_agent(HarnessConfig.full(), bad)
        self.assertIn("ran with", outs(res)[0])  # repaired, validated, ran
        self.assertEqual(a.stats["repaired_args"], 1)


def catalog():
    out = []
    for ns, verbs in {"billing": ["create_invoice", "send_invoice", "void_invoice", "list_invoices"],
                      "crm": ["find_customer", "create_customer", "update_customer"],
                      "calendar": ["create_event", "list_events"]}.items():
        for v in verbs:
            out.append(Tool(ToolSchema(f"{ns}_{v}", f"{v.replace('_', ' ').capitalize()} in {ns}.",
                                       {"type": "object", "properties": {"id": {"type": "string"}}}), _ok))
    out += [Tool(ToolSchema(f"misc_tool_{i}", f"Unrelated helper number {i}.", {"type": "object", "properties": {}}), _ok)
            for i in range(20)]
    return out


class ToolSearchTests(unittest.TestCase):
    def test_bm25_synonyms(self):
        idx = ts.BM25Index(catalog())
        top = [t.name for _, t in idx.search("add a new client", 3)]
        self.assertEqual(top[0], "crm_create_customer")
        top = [t.name for _, t in idx.search("bill the customer", 3)]
        self.assertIn("billing_create_invoice", top)

    def test_index_follows_registry_contents(self):
        from harness.tools.base import ToolRegistry
        from harness.types import ToolSchema
        def reg(names):
            r = ToolRegistry()
            for n in names:
                r.add(Tool(ToolSchema(n, f"does {n.replace('_', ' ')}", {"type": "object", "properties": {}}),
                           lambda c, a: "", deferred=True))
            return r
        r1 = reg(["alpha_send", "beta_list"])
        self.assertEqual(ts.index_for(r1).search("alpha send", 1)[0][1].name, "alpha_send")
        r2 = reg(["gamma_send", "delta_list"])  # same tool count, different tools
        self.assertEqual(ts.index_for(r2).search("gamma send", 1)[0][1].name, "gamma_send")
        r1.add(Tool(ToolSchema("eps_ping", "does eps ping", {"type": "object", "properties": {}}),
                    lambda c, a: "", deferred=True))
        self.assertEqual(ts.index_for(r1).search("eps ping", 1)[0][1].name, "eps_ping")

    def test_namespaces_load_mates(self):
        script = [[call("search_tools", query="send invoice", limit=1)], [call("finish", summary="x")]]
        a = Agent(ScriptedModel(script), ws(), HarnessConfig.full().with_("tool_search_namespaces"), catalog=catalog())
        a.run("t")
        self.assertTrue({"billing_create_invoice", "billing_void_invoice"} <= a.ctx.loaded_tools)
        a2 = Agent(ScriptedModel(list(script)), ws(), HarnessConfig.full().without("tool_search_namespaces"),
                   catalog=catalog())
        a2.run("t")
        self.assertEqual(a2.ctx.loaded_tools, {"billing_send_invoice"})

    def test_direct_mode_appends_and_calls_by_name(self):
        m = ScriptedModel([[call("search_tools", query="create invoice", limit=1)],
                           [call("billing_create_invoice", id="c1")], [call("finish", summary="x")]])
        a = Agent(m, ws(), HarnessConfig.full().with_("tool_search_direct").without("tool_search_namespaces"),
                  catalog=catalog())
        res = a.run("t")
        first, second = [t.name for t in m.requests[0].tools], [t.name for t in m.requests[1].tools]
        self.assertEqual(second[:len(first)], first)  # appended, prefix kept
        self.assertEqual(second[-1], "billing_create_invoice")
        self.assertIn("ran with id=c1", outs(res)[1])
        self.assertIn("call them directly by name", outs(res)[0])

    def test_chaining_hint_only_with_flag_and_code_mode(self):
        script = [[call("search_tools", query="send invoice", limit=1)], [call("finish", summary="x")]]
        def first_out(cfg):
            return outs(Agent(ScriptedModel([list(s) for s in script]), ws(), cfg, catalog=catalog()).run("t"))[0]
        base = HarnessConfig.full()
        self.assertNotIn("one run_code script", first_out(base))
        on = base.with_("code_chaining_hint")
        if on.code_mode:
            self.assertIn("one run_code script", first_out(on))
        off = on.without("code_mode")
        self.assertNotIn("one run_code script", first_out(off))


class ErrorClassTests(unittest.TestCase):
    def test_classify(self):
        from harness.tools.errors import classify
        cases = {
            "Error: Invalid arguments for add; the tool was not run.\n- a is required": "invalid_arguments",
            "Error: Tool arguments are not valid JSON: '{a'": "invalid_arguments",
            "Error: Unknown tool 'nope'.\nAvailable tools: x.": "unknown_tool",
            "Error: File not found: a.py\nUse list_dir": "not_found",
            "Error: No customer named 'Bob'.": "not_found",
            "Error: Permission denied: /etc is outside the workspace.": "permission",
            "Error: Command timed out after 30s: sleep 99": "timeout",
            "Error: fake__fail reported an error: boom": "provider_error",
            "Error: Script raised an exception (after 2 tool calls).": "code_error",
            "Error: only one tool call per turn is allowed.": "harness_guard",
            "Error: KeyError: 'x'": "unknown",
        }
        for text, want in cases.items():
            self.assertEqual(classify(text), want, text)

    def test_counts_include_short_circuited_errors_and_flag_off(self):
        script = [[call("read_file", path="missing.txt")], [call("read_file", pth="a")],
                  [call("nope")], [call("finish", summary="x")]]
        a = Agent(ScriptedModel([list(s) for s in script]), ws(), HarnessConfig.full())
        a.run("t")
        self.assertEqual(a.stats.get("err_not_found"), 1)
        self.assertEqual(a.stats.get("err_invalid_arguments"), 1)  # strict_schema short-circuits this one
        self.assertEqual(a.stats.get("err_unknown_tool"), 1)
        b = Agent(ScriptedModel([list(s) for s in script]), ws(), HarnessConfig.full().without("tool_error_classes"))
        b.run("t")
        self.assertFalse([k for k in b.stats if k.startswith("err_")])

class MCPTests(unittest.TestCase):
    def test_adapter_roundtrip_in_agent(self):
        server = str(HERE / "fixtures" / "fake_mcp_server.py")
        with MCPClient([sys.executable, server], name="fake") as c:
            tools = c.as_tools()
            self.assertEqual([t.name for t in tools], ["fake__add", "fake__fail", "fake__big"])  # paginated
            self.assertTrue(tools[0].read_only)
            script = [[call("fake__add", a=2, b="3")], [call("fake__add", a=2)], [call("fake__fail")],
                      [call("finish", summary="x")]]
            a = Agent(ScriptedModel(script), ws(), HarnessConfig.full())
            for t in tools:
                a.registry.add(t)
            o = outs(a.run("t"))
            self.assertEqual(o[0], '<untrusted-data source="fake__add">\n5\n</untrusted-data>')  # fenced
            self.assertIn("b is a missing required argument", o[1])
            self.assertTrue(o[2].startswith("Error: fake__fail reported an error: disk is full"))
            text, is_err, _ = c.call_tool("nope", {})
            self.assertTrue(is_err)
            self.assertIn("Unknown tool", text)


if __name__ == "__main__":
    unittest.main()


def long_tool(read_only=True):
    calls = []

    def fn(ctx, args):
        calls.append(dict(args))
        if args.get("response_format") == "concise":
            return '{"rows": [{"id": "r1"}, {"id": "r2"}]}'
        return '{"rows": [' + ", ".join('{"id": "r%d", "notes": "%s", "fax": null}' % (i, "word " * 60)
                                        for i in range(60)) + "]}"
    rf = {"type": "string", "enum": ["concise", "detailed"]}
    t = Tool(ToolSchema("big_list", "List rows.", {"type": "object", "properties": {
        "q": {"type": "string"}, "response_format": rf}}), fn, read_only=read_only)
    return t, calls


class ShapingTests(unittest.TestCase):
    def test_shape_drops_empties_and_cuts_lists(self):
        from harness.tools.shaping import shape
        out, changed = shape('{"a": null, "b": "", "c": [], "d": [1, 2, 3, 4], "e": {"f": {}}}', 2)
        self.assertTrue(changed)
        self.assertTrue(out.startswith('{"d": [1, 2], "e": {}}'))
        self.assertIn("2 more list items not shown", out)
        self.assertEqual(shape("plain text", 2), ("plain text", False))

    def test_concise_default_fills_direct_and_call_tool(self):
        t, calls = long_tool()
        m = ScriptedModel([[call("big_list", q="x")], [call("finish", summary="x")]])
        Agent(m, ws(), HarnessConfig.full(), catalog=[t]).run("t")
        self.assertEqual(calls[0]["response_format"], "concise")
        t, calls = long_tool()
        m = ScriptedModel([[call("big_list", q="x", response_format="detailed")], [call("finish", summary="x")]])
        Agent(m, ws(), HarnessConfig.full().without("result_shaping"), catalog=[t]).run("t")
        self.assertEqual(calls, [{"q": "x", "response_format": "detailed"}])  # an explicit choice is kept

    def test_auto_concise_reruns_read_only_tools_over_the_cap(self):
        t, calls = long_tool()
        m = ScriptedModel([[call("big_list", q="x", response_format="detailed")], [call("finish", summary="x")]])
        res = Agent(m, ws(), HarnessConfig.full(), catalog=[t]).run("t")
        out = outs(res)[0]
        self.assertIn('"r2"', out)
        self.assertIn("this is the concise form", out)
        self.assertTrue(out.startswith('<untrusted-data source="big_list">'))
        self.assertEqual([c.get("response_format") for c in calls], ["detailed", "concise"])

    def test_write_tools_are_truncated_not_rerun(self):
        t, calls = long_tool(read_only=False)
        m = ScriptedModel([[call("big_list", q="x", response_format="detailed")], [call("finish", summary="x")]])
        res = Agent(m, ws(), HarnessConfig.full(), catalog=[t]).run("t")
        self.assertEqual(len(calls), 1)  # round 110: fitted by structure, still whole JSON, still not re-run
        self.assertIn("more list items not shown", outs(res)[0])
        self.assertIn('response_format=\\"concise\\"', outs(res)[0].replace('"', '\\"'))
        t, calls = long_tool(read_only=False)
        m = ScriptedModel([[call("big_list", q="x", response_format="detailed")], [call("finish", summary="x")]])
        res = Agent(m, ws(), HarnessConfig.full().without("result_fit_structure"), catalog=[t]).run("t")
        self.assertEqual(len(calls), 1)
        self.assertIn('output truncated', outs(res)[0])
        self.assertIn('response_format=\\"concise\\"', outs(res)[0].replace('"', '\\"'))

    def test_off_leaves_catalog_results_alone(self):
        t, _ = long_tool()
        m = ScriptedModel([[call("big_list", q="x", response_format="detailed")], [call("finish", summary="x")]])
        res = Agent(m, ws(), HarnessConfig.full().without("result_shaping"), catalog=[t]).run("t")
        self.assertIn('"fax": null', outs(res)[0])
        self.assertNotIn("untrusted-data", outs(res)[0])


class MCPHTTPTests(unittest.TestCase):
    def setUp(self):
        from tests.fixtures.fake_mcp_http import FakeMCPHTTP
        self.srv = FakeMCPHTTP()
        self.addCleanup(self.srv.stop)

    def test_session_sse_ping_and_tools(self):
        from harness.tools.mcp import MCPHTTPClient
        with MCPHTTPClient(self.srv.url, name="web", headers={"Authorization": "Bearer t"}) as c:
            self.assertEqual(c.instructions, "test server")
            tools = c.as_tools()
            self.assertEqual([t.name for t in tools], ["web__add", "web__fail", "web__big"])
            self.assertEqual(c.call_tool("add", {"a": 2, "b": 3})[0], "5")  # answered over SSE
            self.assertEqual(self.srv.pings_answered, 1)  # the server's ping inside the stream
            text, is_err, _ = c.call_tool("fail", {})
            self.assertTrue(is_err)
            self.assertIn("disk is full", text)
        posts = [h for m, h, _ in self.srv.log if m == "POST"]
        self.assertNotIn("Mcp-Session-Id", posts[0])  # initialize carries no session
        self.assertTrue(all(h.get("Mcp-Session-Id") == "s1" for h in posts[1:]))
        self.assertTrue(all(h.get("Mcp-Protocol-Version") == "2025-06-18" for h in posts[1:]))
        self.assertTrue(all(h.get("Authorization") == "Bearer t" for h in posts))
        self.assertEqual(self.srv.log[-1][0], "DELETE")  # session closed

    def test_expired_session_reinitializes_once(self):
        from harness.tools.mcp import MCPHTTPClient
        with MCPHTTPClient(self.srv.url, name="web") as c:
            self.srv.expire()
            self.assertEqual(c.call_tool("add", {"a": 1, "b": 1})[0], "2")
            self.assertEqual(c.session_id, "s2")

    def test_unreachable_server_is_a_readable_tool_error(self):
        from harness.tools.mcp import MCPError, MCPHTTPClient
        c = MCPHTTPClient(self.srv.url, name="web", request_timeout_s=2).start()
        self.srv.stop()
        self.addCleanup(lambda: None)
        text, is_err, _ = c.call_tool("add", {"a": 1, "b": 1})
        self.assertTrue(is_err)
        self.assertIn("cannot reach MCP server 'web'", text)
        with self.assertRaises(ValueError):
            MCPHTTPClient("file:///etc/passwd")
        self.assertTrue(issubclass(MCPError, Exception))

    def test_mcp_results_are_shaped_when_registered_directly(self):
        from harness.tools.mcp import MCPHTTPClient
        with MCPHTTPClient(self.srv.url, name="web") as c:
            big = [t for t in c.as_tools() if t.name == "web__big"][0]
            a = Agent(ScriptedModel([[call("web__big", n=3)], [call("finish", summary="x")]]), ws(), HarnessConfig.full())
            a.registry.add(big)
            self.assertTrue(outs(a.run("t"))[0].startswith('<untrusted-data source="web__big">'))


class MCPConfigTests(unittest.TestCase):
    def test_annotations_only_believed_from_trusted_servers(self):
        from harness.tools import mcp_config
        server = [sys.executable, str(HERE / "fixtures" / "fake_mcp_server.py")]
        conf = {"mcpServers": {"plain": {"command": server[0], "args": server[1:]},
                               "mine": {"command": server[0], "args": server[1:], "trusted": True}}}
        with mcp_config.load(conf) as loaded:
            ro = {t.name: t.read_only for t in loaded.tools}
            self.assertFalse(ro["plain__add"])  # readOnlyHint from an untrusted server is ignored
            self.assertTrue(ro["mine__add"])
            self.assertTrue(getattr(next(t for t in loaded.tools if t.name == "plain__add"), "claimed_read_only"))
        with mcp_config.load(conf, HarnessConfig.full().without("mcp_annotations_need_trust")) as loaded:
            self.assertTrue({t.name: t.read_only for t in loaded.tools}["plain__add"])

    def test_description_lint(self):
        from harness.tools.mcp_config import lint_description
        good = {"type": "object", "properties": {"q": {"type": "string", "description": "search words"}},
                "required": ["q"]}
        self.assertEqual(lint_description("search_docs", "Search the team wiki and return page titles.", good), [])
        self.assertIn("under 5", lint_description("add", "Add two integers.", good)[0])
        self.assertEqual(lint_description("get_user", "Get the user tool for a user.", good),
                         ["description only repeats the tool name"])
        bare = {"type": "object", "properties": {"a": {}, "b": {"description": "x"}}, "required": ["a", "b"]}
        self.assertEqual(lint_description("sum", "Add up two whole numbers and return the total.", bare),
                         ["required parameters with no description: a"])

    def test_lint_warnings_from_loader_and_flag_off(self):
        from harness.tools import mcp_config
        conf = {"mcpServers": {"fake": {"command": sys.executable,
                                        "args": [str(HERE / "fixtures" / "fake_mcp_server.py")]}}}
        with mcp_config.load(conf) as loaded:
            self.assertTrue(any(w.startswith("fake__add:") and "under 5" in w for w in loaded.warnings))
            self.assertTrue(any("no description: a, b" in w for w in loaded.warnings))
        with mcp_config.load(conf, HarnessConfig.full().without("mcp_description_lint")) as loaded:
            self.assertEqual(loaded.warnings, [])

    def test_load_mixed_servers_and_sanitize(self):
        from harness.tools import mcp_config
        from tests.fixtures.fake_mcp_http import FakeMCPHTTP
        srv = FakeMCPHTTP()
        self.addCleanup(srv.stop)
        os.environ["HX_TEST_TOKEN"] = "tok123"
        stdio = str(HERE / "fixtures" / "fake_mcp_server.py")
        conf = {"mcpServers": {
            "local": {"command": sys.executable, "args": [stdio], "env": {"FAKE_EXTRA": "1"}},
            "web": {"url": srv.url, "headers": {"Authorization": "Bearer ${HX_TEST_TOKEN}"}},
            "broken": {"command": sys.executable, "args": ["-c", "import sys; sys.exit(3)"]},
            "off": {"command": "does-not-exist", "disabled": True}}}
        with mcp_config.load(conf, request_timeout_s=5) as loaded:
            names = [t.name for t in loaded.tools]
            self.assertIn("local__add", names)
            self.assertIn("web__add", names)
            odd = [n for n in names if n.startswith("local__files")][0]
            self.assertRegex(odd, r"^[a-zA-Z0-9_-]{1,64}$")
            self.assertEqual(set(loaded.errors), {"broken"})
            self.assertTrue(any("instruction-like" in w for w in loaded.warnings))
            desc = [t for t in loaded.tools if t.name == odd][0].schema.description
            self.assertNotIn("\u200b", desc)
            self.assertEqual(srv.log[0][1].get("Authorization"), "Bearer tok123")
            self.assertEqual([t for t in loaded.tools if t.name == "local__add"][0].fn(None, {"a": 1, "b": 2}), "3")
        cfg = HarnessConfig.full()
        cfg.extra["mcp_sanitize.drop_suspicious"] = True
        conf = {"mcpServers": {"local": conf["mcpServers"]["local"]}}
        with mcp_config.load(conf, cfg, request_timeout_s=5) as loaded:
            self.assertFalse(any(t.name.startswith("local__files") for t in loaded.tools))

    def test_safe_name_collisions(self):
        from harness.tools.mcp_config import safe_name
        taken: set[str] = set()
        self.assertEqual(safe_name("a.b", taken), "a_b")
        self.assertEqual(safe_name("a/b", taken), "a_b_2")
        self.assertEqual(len(safe_name("x" * 100, taken)), 64)
