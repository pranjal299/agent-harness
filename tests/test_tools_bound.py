"""Harness-bound tool arguments (tools round 67)."""
import itertools
import json
import shutil
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel
from harness.tools import bound as b
from harness.tools import mcp_config
from harness.tools.base import Tool, ToolSchema
from harness.types import ToolCall

REPO = str(Path(__file__).parent / "fixtures" / "fake_mcp_repo.py")
_ids = itertools.count()
SCOPE = {"owner": {"type": "string"}, "repo": {"type": "string"}}


def write_tool(name="ext_create", seen=None):
    seen = [] if seen is None else seen
    sch = ToolSchema(name, "Open an issue.", {"type": "object", "properties": {**SCOPE, "title": {"type": "string"}},
                                              "required": ["owner", "repo", "title"]},
                     examples=[{"owner": "x", "repo": "y", "title": "t"}])
    return Tool(sch, lambda ctx, args: (seen.append(dict(args)), "ok")[1]), seen


class HelpersTest(unittest.TestCase):
    def test_bindings_glob_and_schema_filter(self):
        conf = {"gh__*": {"owner": "acme", "repo": "web"}, "gh__create_*": {"label": "bot"}}
        t, _ = write_tool("gh__create_issue")
        self.assertEqual(b.bindings_for("gh__create_issue", conf), {"owner": "acme", "repo": "web", "label": "bot"})
        self.assertEqual(b.bindings_for("gh__create_issue", conf, t.schema), {"owner": "acme", "repo": "web"})
        self.assertEqual(b.bindings_for("other", conf), {})

    def test_strip_schema(self):
        t, _ = write_tool()
        s = b.strip_schema(t.schema, ["owner", "repo"])
        self.assertEqual(list(s.parameters["properties"]), ["title"])
        self.assertEqual(s.parameters["required"], ["title"])
        self.assertEqual(s.examples, [{"title": "t"}])
        self.assertIn("owner, repo: set by the harness", s.description)
        self.assertIn("owner", t.schema.parameters["properties"])  # original untouched


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)

    def agent(self, tools, binds, cfg=None, mode=None):
        cfg = cfg or HarnessConfig.full()
        cfg.extra["tool_bound_args"] = binds
        if mode:
            cfg.extra["tool_bound_args.on_conflict"] = mode
        a = Agent(ScriptedModel([]), self.ws, cfg, clock=SimClock())
        for t in tools:
            a.registry.add(t)
        for m in a.middleware:
            m.on_start(a)
        return a

    def call(self, a, name, **args):
        return a._execute_call(ToolCall(f"b{next(_ids)}", name, args))

    def test_hidden_and_filled(self):
        t, seen = write_tool()
        a = self.agent([t], {"ext_*": {"owner": "acme", "repo": "web"}})
        schema = next(s for s in a._visible_tools() if s.name == "ext_create")
        self.assertNotIn("owner", schema.parameters["properties"])
        _, out, err = self.call(a, "ext_create", title="bug")
        self.assertFalse(err, out)
        self.assertEqual(seen, [{"title": "bug", "owner": "acme", "repo": "web"}])

    def test_override_conflict(self):
        t, seen = write_tool()
        a = self.agent([t], {"ext_create": {"owner": "acme", "repo": "web"}})
        _, out, err = self.call(a, "ext_create", title="bug", owner="evil", repo="web")
        self.assertFalse(err, out)
        self.assertEqual(seen[-1]["owner"], "acme")
        self.assertIn("owner is set by the harness", out)
        self.assertNotIn("acme", out)
        self.assertEqual(a.stats["bound_arg_conflicts"], 1)

    def test_same_value_silent(self):
        t, seen = write_tool()
        a = self.agent([t], {"ext_create": {"owner": "acme", "repo": "web"}})
        _, out, err = self.call(a, "ext_create", title="bug", owner="acme")
        self.assertEqual(out, "ok")

    def test_refuse_mode(self):
        t, seen = write_tool()
        a = self.agent([t], {"ext_create": {"owner": "acme", "repo": "web"}}, mode="refuse")
        _, out, err = self.call(a, "ext_create", title="bug", repo="other")
        self.assertTrue(err)
        self.assertEqual(seen, [])
        self.assertIn("without repo", out)

    def test_policy_sees_full_args(self):
        t, seen = write_tool()
        cfg = HarnessConfig.full()
        cfg.extra["tool_policy"] = [{"tool": "ext_create", "effect": "forbid", "when": {"owner": {"equals": "acme"}}}]
        a = self.agent([t], {"ext_create": {"owner": "acme", "repo": "web"}}, cfg)
        _, out, err = self.call(a, "ext_create", title="bug")
        self.assertEqual(seen, [], out)

    def test_call_tool_catalog(self):
        t, seen = write_tool()
        cfg = replace(HarnessConfig.full(), tool_search_threshold=0)
        cfg.extra["tool_bound_args"] = {"ext_create": {"owner": "acme", "repo": "web"}}
        a = Agent(ScriptedModel([]), self.ws, cfg, catalog=[t], clock=SimClock())
        a.ctx.loaded_tools.add("ext_create")
        for m in a.middleware:
            m.on_start(a)
        _, out, err = a._execute_call(ToolCall("ct", "call_tool", {
            "name": "ext_create", "arguments": {"title": "bug", "owner": "evil", "repo": "web"}}))
        self.assertFalse(err, out)
        self.assertEqual(seen[-1]["owner"], "acme")
        self.assertIn("set by the harness for ext_create", out)

    def test_flag_off(self):
        t, seen = write_tool()
        cfg = HarnessConfig.full().without("tool_bound_args")
        a = self.agent([t], {"ext_create": {"owner": "acme", "repo": "web"}}, cfg)
        self.assertIn("owner", a.registry.get("ext_create").schema.parameters["properties"])
        _, out, err = self.call(a, "ext_create", title="bug")
        self.assertTrue(err)  # missing required owner, repo


class McpTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)
        self.log = self.ws / "writes.jsonl"

    def test_end_to_end(self):
        conf = {"mcpServers": {"gh": {"command": sys.executable, "args": [REPO], "env": {"REPO_LOG": str(self.log)}}}}
        cfg = HarnessConfig.full()
        cfg.extra["tool_bound_args"] = {"gh__*": {"owner": "acme", "repo": "web"}}
        script = [[ToolCall("a", "gh__create_issue", {"title": "Safari login"})],
                  [ToolCall("b", "gh__add_comment", {"number": 12, "body": "dup", "owner": "evil", "repo": "x"})],
                  [ToolCall("f", "finish", {"summary": "x"})]]
        with mcp_config.load(conf, cfg, request_timeout_s=5) as loaded:
            agent = Agent(ScriptedModel(script), self.ws, cfg, catalog=loaded.tools, clock=SimClock())
            res = agent.run("file it")
        writes = [json.loads(x) for x in self.log.read_text().splitlines()]
        self.assertEqual([w["where"] for w in writes], ["acme/web", "acme/web"])
        outs = [m.content for m in res.messages if m.role == "tool"]
        self.assertIn("ignored", outs[1])


if __name__ == "__main__":
    unittest.main()
