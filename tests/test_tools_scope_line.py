import json
import shutil
import tempfile
import unittest

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.base import Tool
from harness.tools.scopeline import scope
from harness.types import ToolCall, ToolSchema

RECS = [{"id": f"r{i}", "amount": i} for i in range(30)]


class ScopeLineTest(unittest.TestCase):
    def setUp(self):
        self.dirs = []

    def tearDown(self):
        for d in self.dirs:
            shutil.rmtree(d, ignore_errors=True)

    def call(self, reply, args=None, cfg=None, read_only=True):
        t = Tool(ToolSchema("shop__list", "List.", {"type": "object", "properties": {"limit": {"type": "integer"}}}),
                 lambda c, a: reply, read_only=read_only)
        t.external = True
        ws = tempfile.mkdtemp()
        self.dirs.append(ws)
        a = Agent(ScriptedModel([]), ws, cfg or HarnessConfig.full(), catalog=[t])
        for m in a.middleware:
            m.on_start(a)
        return str(a._execute_call(ToolCall("c", "shop__list", args or {}))[1])

    def test_page_of_larger_total_with_harness_cut(self):
        out = self.call(json.dumps({"orders": RECS, "has_more": True, "next_cursor": "x", "total_count": 137}))
        self.assertIn("[harness] Scope: you see 25 of the 30 records this call returned; the service reports 137 in "
                      "all, with more pages", out)
        self.assertIn("cover these 25 records only", out)

    def test_bound_and_limit_and_nested_cursor(self):
        out = self.call(json.dumps({"hits": {"total": {"value": 10000, "relation": "gte"}, "hits": RECS[:10]}}))
        self.assertIn("reports at least 10000 in all", out)
        out = self.call(json.dumps(RECS[:20]), {"limit": 20})
        self.assertIn("exactly the 20 you asked for came back", out)
        out = self.call(json.dumps({"messages": RECS[:20], "response_metadata": {"next_cursor": "abc"}}))
        self.assertIn("the service says more pages exist", out)

    def test_complete_results_get_nothing(self):
        for reply, args in ((json.dumps({"orders": RECS[:12], "has_more": False}), {}),
                            (json.dumps({"items": RECS[:8], "total_count": 8}), {}),
                            (json.dumps(RECS[:7]), {"limit": 20}),
                            (json.dumps({"items": RECS[:20], "total": 20}), {"limit": 20}),
                            (json.dumps({"count": 18, "next": None, "results": RECS[:18]}), {}),
                            ("plain text, 3 results", {}),
                            (json.dumps({"user": "u", "name": "x"}), {})):
            self.assertNotIn("[harness] Scope", self.call(reply, args), reply[:60])

    def test_flag_off_and_writes_get_nothing(self):
        reply = json.dumps({"orders": RECS[:10], "has_more": True})
        self.assertNotIn("Scope", self.call(reply, cfg=HarnessConfig.full().without("result_scope_line")))
        self.assertNotIn("Scope", self.call(reply, read_only=False))

    def test_page_number_styles_and_nesting(self):
        s = scope(json.dumps({"content": RECS[:20], "totalElements": 120, "totalPages": 6, "number": 0, "last": False}), {})
        self.assertEqual((s["total"], s["more"]), (120, True))
        s = scope(json.dumps({"content": RECS[:9], "totalElements": 9, "totalPages": 1, "number": 0, "last": True}), {})
        self.assertFalse(s["partial"])
        s = scope(json.dumps({"data": RECS[:15], "current_page": 1, "last_page": 5, "per_page": 15}), {})
        self.assertTrue(s["more"])
        s = scope(json.dumps({"records": RECS[:20], "meta": {"pagination": {"page": 1, "total_pages": 5}}}), {})
        self.assertTrue(s["more"])
        s = scope(json.dumps({"data": {"orders": {"edges": [{"node": r} for r in RECS[:10]],
                                                  "pageInfo": {"hasNextPage": True, "endCursor": "x"}}}}), {})
        self.assertEqual((s["n"], s["more"]), (10, True))
        s = scope(json.dumps({"data": {"orders": {"edges": [{"node": r} for r in RECS[:6]],
                                                  "pageInfo": {"hasNextPage": False}}}}), {})
        self.assertFalse(s["partial"])
        s = scope(json.dumps({"@odata.count": 150, "value": RECS[:25]}), {})
        self.assertEqual(s["total"], 150)

    def test_scope_facts(self):
        s = scope(json.dumps({"count": 95, "next": "https://x/?page=2", "results": RECS[:20]}), {})
        self.assertEqual((s["n"], s["total"], s["more"]), (20, 95, True))
        s = scope(json.dumps({"total_count": 5000, "incomplete_results": True, "items": RECS[:10]}), {})
        self.assertEqual(s["bound"], "about")
        self.assertIsNone(scope(json.dumps({"a": RECS, "b": RECS}), {}))  # two lists: not sure which


if __name__ == "__main__":
    unittest.main()
