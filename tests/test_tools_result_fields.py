"""Model-selected result fields for MCP tools (tools round 46)."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import result_fields as rf
from harness.tools.mcp import MCPClient
from harness.types import ToolCall

HERE = Path(__file__).parent
SERVER = str(HERE / "fixtures" / "fake_mcp_fields.py")


class ResultFieldsTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.log = self.ws / "calls.log"
        self.clients = []

    def tearDown(self):
        for c in self.clients:
            c.close()
        shutil.rmtree(self.ws, ignore_errors=True)

    def agent(self, config=None, **env):
        e = {**os.environ, "FAKE_LOG": str(self.log), **{f"FAKE_{k.upper()}": str(v) for k, v in env.items()}}
        c = MCPClient([sys.executable, SERVER], name="tracker", env=e).start()
        self.clients.append(c)
        return Agent(ScriptedModel([]), self.ws, config or HarnessConfig.full(), catalog=c.as_tools())

    def call(self, a, tool, **args):
        _, out, err = a._execute_call(ToolCall("c", tool, args))
        return str(out), err

    def sent(self):
        return [json.loads(l) for l in self.log.read_text().splitlines()]

    # ---- helpers
    def test_field_paths_walk_arrays_and_objects(self):
        schema = {"type": "object", "properties": {"items": {"type": "array", "items": {"type": "object", "properties": {
            "n": {"type": "integer"}, "a": {"type": "object", "properties": {"x": {"type": "string"}}},
            "tags": {"type": "array", "items": {"type": "string"}}}}}, "total": {"type": "integer"}}}
        self.assertEqual(rf.field_paths(schema), ["items.n", "items.a.x", "items.tags", "total"])
        self.assertTrue(rf.valid_path(schema, "items.a"))
        self.assertTrue(rf.valid_path(schema, "items"))
        self.assertFalse(rf.valid_path(schema, "items.zz"))

    def test_project(self):
        v = {"items": [{"n": 1, "a": {"x": "q", "y": 2}, "b": 3}, {"n": 2, "a": {"x": "r"}}], "total": 2}
        self.assertEqual(rf.project(v, [["items", "n"], ["items", "a", "x"]]),
                         {"items": [{"n": 1, "a": {"x": "q"}}, {"n": 2, "a": {"x": "r"}}]})

    # ---- schema
    def test_schema_gets_argument_and_field_list(self):
        a = self.agent()
        t = a.registry.get("tracker__list_issues")
        self.assertIn("result_fields", t.schema.parameters["properties"])
        self.assertIn("items.title", t.schema.description)
        self.assertNotIn("result_fields", a.registry.get("tracker__plain").schema.parameters["properties"])

    def test_flag_off_leaves_schema_alone(self):
        a = self.agent(HarnessConfig.full().without("mcp_result_fields"))
        self.assertNotIn("result_fields", a.registry.get("tracker__list_issues").schema.parameters["properties"])

    # ---- calls
    def test_only_selected_fields_come_back_and_server_never_sees_the_argument(self):
        a = self.agent()
        out, err = self.call(a, "tracker__list_issues", state="open", result_fields=["items.number", "items.title"])
        self.assertFalse(err, out)
        self.assertIn('"number":40,', out)  # all 40 items, not the first 25
        self.assertIn("Issue 40", out)
        self.assertNotIn("avatar_url", out)
        self.assertNotIn("Steps to reproduce", out)
        self.assertEqual(self.sent()[-1]["arguments"], {"state": "open"})
        # json_sql's offer on the saved full result sits outside the fence and names no columns
        self.assertIn("items (40 rows)", out.split("</untrusted-data>")[-1])
        self.assertGreater(a.stats["result_fields_saved_tokens"], 2000)

    def test_capped_list_keeps_pointer_and_most_items(self):
        out, _ = self.call(self.agent(n=100), "tracker__list_issues",
                           result_fields=["items.number", "items.title", "items.state", "items.labels"])
        self.assertIn(".harness/spill/", out)
        self.assertIn("output truncated", out)
        self.assertGreater(out.count("Issue "), 80)

    def test_full_result_is_saved_and_readable(self):
        a = self.agent()
        out, _ = self.call(a, "tracker__list_issues", result_fields=["items.number"])
        path = next(w for w in out.split() if w.startswith(".harness/spill/"))
        data = json.loads((self.ws / path.rstrip(".")).read_text())
        self.assertEqual(len(data["items"]), 40)
        self.assertIn("avatar_url", data["items"][0]["author"])

    def test_unknown_field_refused_before_the_call(self):
        a = self.agent()
        out, err = self.call(a, "tracker__list_issues", result_fields=["items.nope"])
        self.assertTrue(err)
        self.assertIn("items.title", out)
        self.assertFalse(self.log.exists())
        self.assertEqual(a.stats["result_fields_refused"], 1)

    def test_comma_string_accepted(self):
        out, err = self.call(self.agent(), "tracker__list_issues", result_fields="items.number, items.state")
        self.assertFalse(err, out)
        self.assertIn('"state":"open"', out)

    def test_whole_object_path(self):
        out, err = self.call(self.agent(), "tracker__list_issues", result_fields=["items.author", "total"])
        self.assertIn('"login":"user1"', out)
        self.assertIn('"total":40', out)

    def test_without_fields_the_call_is_unchanged(self):
        out, err = self.call(self.agent(), "tracker__list_issues")
        self.assertFalse(err, out)
        self.assertNotIn("Only ", out)

    def test_no_structured_content_returns_text_with_note(self):
        out, err = self.call(self.agent(no_struct=1, n=3), "tracker__list_issues", result_fields=["items.number"])
        self.assertIn("could not apply", out)
        self.assertIn("Issue 3", out)

    def test_flag_off_gives_the_full_result(self):
        a = self.agent(HarnessConfig.full().without("mcp_result_fields"))
        out, _ = self.call(a, "tracker__list_issues", result_fields=["items.number"])
        self.assertIn("avatar_url", out)
        self.assertEqual(a.stats.get("result_fields_used", 0), 0)


if __name__ == "__main__":
    unittest.main()
