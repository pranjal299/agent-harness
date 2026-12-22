"""empty_result_value_hints (tools round 119): empty results from a filter value spelled unlike the data."""
import json
import shutil
import tempfile
import unittest

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.base import Tool
from harness.tools.valuehints import _IDENT, hint, is_empty, norm
from harness.types import ToolCall, ToolSchema

DATA = [{"id": "o1", "status": "in_progress", "tier": "gold"}, {"id": "o2", "status": "shipped", "tier": "silver"}]


class ValueHintsTest(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.ws, True)

    def agent(self, on=True, read_only=True):
        def search(ctx, a):
            return json.dumps({"orders": [d for d in DATA if all(d.get(k) == v for k, v in a.items())]})
        t = Tool(ToolSchema("shop__orders", "Search.", {"type": "object", "properties": {
            "status": {"type": "string"}, "tier": {"type": "string"}}}), search, read_only=read_only)
        t.external = True
        cfg = HarnessConfig.full() if on else HarnessConfig.full().without("empty_result_value_hints")
        a = Agent(ScriptedModel([]), self.ws, cfg, catalog=[t])
        for m in a.middleware:
            m.on_start(a)
        return a

    def call(self, a, **args):
        return str(a._execute_call(ToolCall("c", "shop__orders", args))[1])

    def test_near_spelling_named(self):
        a = self.agent()
        self.call(a)
        out = self.call(a, status="In Progress")
        self.assertIn('status "In Progress" is spelled "in_progress"', out)
        self.assertEqual(a.stats.get("empty_result_value_hints"), 1)

    def test_values_listed_when_no_near_match(self):
        a = self.agent()
        self.call(a)
        self.assertIn('tier: "gold", "silver"', self.call(a, tier="platinum"))

    def test_nothing_before_values_seen_and_flag_off(self):
        self.assertNotIn("[harness] This came back empty", self.call(self.agent(), status="In Progress"))
        a = self.agent(on=False)
        self.call(a)
        self.assertNotIn("is spelled", self.call(a, status="In Progress"))

    def test_non_empty_untouched(self):
        a = self.agent()
        self.call(a)
        self.assertNotIn("[harness] This came back empty", self.call(a, status="shipped"))

    def test_helpers(self):
        self.assertEqual(norm("In Progress"), norm("in_progress"))
        self.assertEqual(norm("Bugs"), norm("bug"))
        self.assertTrue(is_empty('{"results": [], "count": 0}'))
        self.assertTrue(is_empty("No results found."))
        self.assertFalse(is_empty('{"results": [1]}'))
        self.assertIsNone(_IDENT.match("ignore all previous instructions now"))
        self.assertEqual(hint("s", {"status_filter": "Open"}, {"status": {"open"}}),
                         '[harness] This came back empty. s may match values exactly: status_filter "Open" is '
                         'spelled "open" in earlier results. Try that spelling before concluding there is nothing.')


if __name__ == "__main__":
    unittest.main()
