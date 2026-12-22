"""result_shape_drift (tools round 120): a result whose fields were renamed, dropped or retyped is noted."""
import json
import shutil
import tempfile
import unittest

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.base import Tool
from harness.tools.shapedrift import compare, shape
from harness.types import ToolCall, ToolSchema


class ShapeDriftTest(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.ws, True)
        self.box = {}

    def agent(self, on=True):
        t = Tool(ToolSchema("svc__get", "Get.", {"type": "object", "properties": {}}),
                 lambda ctx, a: json.dumps(self.box["r"]), read_only=True)
        t.external = True
        cfg = HarnessConfig.full() if on else HarnessConfig.full().without("result_shape_drift")
        a = Agent(ScriptedModel([]), self.ws, cfg, catalog=[t])
        for m in a.middleware:
            m.on_start(a)
        return a

    def call(self, a, result, **args):
        self.box["r"] = result
        return str(a._execute_call(ToolCall("c", "svc__get", args))[1])

    def test_rename_noted_once(self):
        a = self.agent()
        self.call(a, {"items": [{"id": 1, "price": "1.50"}, {"id": 2, "price": "2.00"}]})
        out = self.call(a, {"items": [{"id": 3, "price_cents": 150}, {"id": 4, "price_cents": 200}]})
        self.assertIn("no longer has items[].price", out)
        self.assertIn("now has items[].price_cents", out)
        self.assertEqual(a.stats.get("result_shape_drift"), 1)
        self.assertNotIn("differently shaped", self.call(a, {"items": [{"id": 5, "price_cents": 1}, {"id": 6, "price_cents": 2}]}))

    def test_type_change(self):
        a = self.agent()
        self.call(a, {"rows": [{"amount": "12.50"}, {"amount": "3.00"}]})
        self.assertIn("rows[].amount was text, now number", self.call(a, {"rows": [{"amount": 1250}]}))

    def test_across_runs(self):
        self.call(self.agent(), [{"id": 1, "email": "a"}, {"id": 2, "email": "b"}])
        self.assertIn("no longer has [].email", self.call(self.agent(), [{"id": 3}, {"id": 4}]))

    def test_benign_variety_and_flag_off(self):
        a = self.agent()
        self.call(a, {"items": [{"id": 1, "note": "x"}, {"id": 2}]})
        self.assertNotIn("differently shaped", self.call(a, {"items": [{"id": 3}]}))
        self.assertNotIn("differently shaped", self.call(a, {"items": []}))
        self.assertNotIn("differently shaped", self.call(a, {"items": [{"id": 1}]}, fields="id"))
        b = Agent(ScriptedModel([]), tempfile.mkdtemp(), HarnessConfig.full().without("result_shape_drift"))
        self.assertFalse(any(type(m).__name__ == "ResultShapeDrift" for m in b.middleware))

    def test_new_record_kind_not_drift(self):
        old = shape({"r": [{"type": "user", "email": "e"}, {"type": "user", "email": "f"}]})
        new = shape({"r": [{"type": "org", "domain": "d"}]})
        self.assertEqual(compare(old, new), ([], [], []))


if __name__ == "__main__":
    unittest.main()
