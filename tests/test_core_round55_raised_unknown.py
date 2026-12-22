"""Lead round 55: a write whose client raises a timeout (not a ToolError) counts as an unknown outcome for
retry_safety, so an exact resend is held once until the service is read (found by the evals toolcrash family)."""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent
from harness.config import recommended
from harness.models.scripted import ScriptedModel, call
from harness.tools.base import Tool
from harness.types import ToolCall, ToolSchema


class RaisedTimeoutHoldsResend(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.orders = []

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def _agent(self, exc):
        def place(ctx, args):
            self.orders.append(args["sku"])
            if len(self.orders) == 1:
                raise exc
            return "placed"

        def lookup(ctx, args):
            return str(self.orders)
        schema = {"type": "object", "properties": {"sku": {"type": "string"}}, "required": ["sku"]}
        tools = [Tool(ToolSchema("shop__order_place", "x", schema), place),
                 Tool(ToolSchema("shop__order_lookup", "x", schema), lookup, read_only=True)]
        for t in tools:
            t.external = True
        return Agent(ScriptedModel([]), self.ws, recommended(), catalog=tools)

    def run_call(self, a, name):
        return str(a._execute_call(ToolCall(f"c{len(self.orders)}{name}", name, {"sku": "A1"}))[1])

    def test_timeout_then_exact_resend_is_held(self):
        a = self._agent(TimeoutError("The read operation timed out"))
        self.assertIn("failed unexpectedly", self.run_call(a, "shop__order_place"))
        self.assertIn("was not sent again", self.run_call(a, "shop__order_place"))
        self.assertEqual(len(self.orders), 1)
        self.assertEqual(a.stats.get("retry_safety_unknown"), 1)

    def test_hold_is_bounded(self):
        a = self._agent(TimeoutError("timed out"))
        self.run_call(a, "shop__order_place")
        self.run_call(a, "shop__order_lookup")
        outs = [self.run_call(a, "shop__order_place") for _ in range(3)]
        self.assertTrue(any("placed" in o for o in outs))


if __name__ == "__main__":
    unittest.main()
