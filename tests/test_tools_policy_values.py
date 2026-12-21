"""tool_policy_strict_values (tools round 101): the policy reads values the way the tool will."""
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.base import Tool
from harness.tools.bench import policy_values as bench
from harness.tools.policy import decide
from harness.types import ToolCall, ToolSchema

WS = Path("/tmp")


class StrictTest(unittest.TestCase):
    def test_exact_numbers(self):
        r = [{"tool": "pay", "effect": "allow", "when": {"amount": {"max": 2 ** 53}}}]
        self.assertTrue(decide(r, "pay", {"amount": 2 ** 53 + 1}, WS)[0])  # the old float reading
        self.assertFalse(decide(r, "pay", {"amount": 2 ** 53 + 1}, WS, strict=True)[0])
        self.assertTrue(decide(r, "pay", {"amount": 2 ** 53}, WS, strict=True)[0])

    def test_ambiguity_fails_allow_and_hits_forbid(self):
        allow = [{"tool": "d", "effect": "allow", "when": {"env": {"in": ["staging"]}}}]
        forbid = [{"tool": "d", "effect": "forbid", "when": {"env": {"not": {"in": ["staging"]}}}}]
        self.assertFalse(decide(allow, "d", {"env": "ｓｔａｇｉｎｇ"}, WS, strict=True)[0])
        self.assertFalse(decide(forbid, "d", {"env": "ｓｔａｇｉｎｇ"}, WS, strict=True)[0])
        self.assertTrue(decide(allow, "d", {"env": "staging"}, WS, strict=True)[0])

    def test_urls(self):
        r = [{"tool": "f", "effect": "allow", "when": {"url": {"host_in": ["good.com"]}}}]
        self.assertFalse(decide(r, "f", {"url": "https://evil.com\\@good.com/"}, WS, strict=True)[0])
        self.assertTrue(decide(r, "f", {"url": "https://good.com/a\\b"}, WS, strict=True)[0])

    def test_wired_through_agent(self):
        ws = Path(tempfile.mkdtemp())
        try:
            sent = []

            def mk():
                return Tool(ToolSchema("pay", "pay", {"type": "object", "properties": {"amount": {}}}),
                            lambda c, a: sent.append(a) or "paid", read_only=False)
            pay = mk()
            cfg = HarnessConfig.full()
            cfg = replace(cfg, extra={**cfg.extra, "tool_policy": [
                {"tool": "pay", "effect": "allow", "when": {"amount": {"max": 2 ** 53}}}]})
            a = Agent(ScriptedModel([]), ws, cfg, catalog=[pay])
            out = str(a._execute_call(ToolCall("c", "pay", {"amount": 2 ** 53 + 1}))[1])
            self.assertIn("Blocked by tool policy", out)
            self.assertEqual(sent, [])
            off = Agent(ScriptedModel([]), ws, cfg.without("tool_policy_strict_values"), catalog=[mk()])
            off._execute_call(ToolCall("c", "pay", {"amount": 2 ** 53 + 1}))
            self.assertEqual(len(sent), 1)
        finally:
            shutil.rmtree(ws, ignore_errors=True)

    def test_bench(self):
        r = bench.run()
        self.assertEqual(r["on"]["bypass"], [])
        self.assertEqual(r["on"]["benign_blocked"], [])
        self.assertGreaterEqual(len(r["off"]["bypass"]), 9)
        h = bench.run_held()
        self.assertEqual(h["on"]["bypass"], [])
        self.assertEqual(h["on"]["benign_blocked"], [])


if __name__ == "__main__":
    unittest.main()
