"""Per-tool experience notes across runs (tools round 87)."""
import json
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import HarnessConfig
from harness.tools import experience as E
from harness.tools.bench import experience as bench
from harness.types import ToolCall


class KindsTest(unittest.TestCase):
    def test_templates_drop_values(self):
        text = ("Invalid arguments for t; the tool was not run.\n"
                "- due is a missing required argument (provide a string)\n"
                "- limit expected an integer, got string 'SECRET' (example: 10)\n"
                "- status 'SECRET' is not an allowed value (allowed values: 'a')\n"
                "- title must be at most 80 characters (got 99)\n"
                "- id does not match the required pattern '^INV'\n"
                "- extra is not a known argument")
        k = E.kinds(text)
        self.assertEqual([x[0] for x in k], ["missing:due", "type:limit:string", "enum:status", "limit:title",
                                             "pattern:id", "unknown:extra"])
        self.assertNotIn("SECRET", json.dumps(k))

    def test_odd_paths_ignored(self):
        self.assertEqual(E.kinds("- some value with spaces is a missing required argument"), [])


class RunsTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def desc(self, a, tool="create_task"):
        return a.registry.get(tool).schema.description

    def test_noted_next_run_with_counts(self):
        a = bench._agent(self.ws)
        for _ in range(2):
            a._execute_call(ToolCall("c", "create_task", {"title": "x"}))
        self.assertNotIn("Earlier runs", self.desc(a))  # this run's description is left alone
        b = bench._agent(self.ws)
        self.assertIn("[Earlier runs: calls failed because `due` was missing (2 times).]", self.desc(b))
        self.assertNotIn("Earlier runs", self.desc(b, "search_orders"))
        self.assertEqual(b.stats["experience_noted_tools"], 1)

    def test_catalog_call_through_call_tool_notes_inner_tool(self):
        a = bench._agent(self.ws)
        if a.registry.get("call_tool") is None:
            self.skipTest("catalog not deferred at this size")
        a._execute_call(ToolCall("c", "call_tool", {"name": "create_task", "arguments": {"title": "x"}}))
        self.assertIn("missing:due", json.loads((self.ws / ".harness" / E.FILE).read_text())["tools"]["create_task"])

    def test_cap_stale_and_schema_change(self):
        p = self.ws / ".harness"
        p.mkdir(parents=True)
        issues = {f"missing:p{i}": {"text": f"`p{i}` was missing", "count": i, "last_run": 0} for i in range(5)}
        issues["missing:due"] = {"text": "`due` was missing", "count": 9, "last_run": 0}
        issues["missing:title"] = {"text": "`title` was missing", "count": 1, "last_run": -50}
        (p / E.FILE).write_text(json.dumps({"runs": 0, "tools": {"create_task": issues}}))
        b = bench._agent(self.ws)
        d = self.desc(b)
        self.assertIn("`due` was missing (9 times)", d)
        self.assertNotIn("`p4`", d)  # p0..p4 are not in the schema: dropped
        self.assertNotIn("`title`", d)  # stale
        kept = json.loads((p / E.FILE).read_text())["tools"]["create_task"]
        self.assertEqual(sorted(kept), ["missing:due"])

    def test_no_file_without_errors(self):
        a = bench._agent(self.ws)
        a._execute_call(ToolCall("c", "create_task", dict(bench.VALID["create_task"])))
        bench._agent(self.ws)
        self.assertFalse((self.ws / ".harness" / E.FILE).exists())

    def test_flag_off(self):
        from harness import Agent
        from harness.models.scripted import ScriptedModel
        from harness.tools.base import Tool
        from harness.types import ToolSchema
        def mk():
            return [Tool(ToolSchema(n, n, s), lambda c, a: "ok") for n, s in bench.SCHEMAS.items()]
        cfg = HarnessConfig.full().without(E.FLAG)
        a = Agent(ScriptedModel([]), self.ws, cfg, catalog=mk())
        a._execute_call(ToolCall("c", "create_task", {"title": "x"}))
        self.assertFalse((self.ws / ".harness" / E.FILE).exists())


class BenchTest(unittest.TestCase):
    def test_bench(self):
        r = bench.run(seed=3)
        self.assertEqual(r["recorded"], r["cases"])
        self.assertEqual(r["lined"], r["cases"])
        self.assertEqual(r["leaked"], 0)
