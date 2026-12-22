"""Lead round 51: the call an approver says yes to is the call that runs (Effect Binding, arXiv 2610.21063: approvers
judging the agent's narration caught 30% of bad calls, approvers shown a card rendered from the stored call 98%).

Our approvers already get the tool name and the arguments from the call record, never the model's text. This test
pins the other half: with the recommended preset, every middleware that changes arguments (type coercion, the
idempotency key that retry_safety fills in) runs before the approver is asked, so the arguments approved are
exactly the arguments the tool receives. A layer that edits arguments after the approval would fail it."""
from __future__ import annotations

import copy
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent
from harness.config import recommended
from harness.models.scripted import ScriptedModel
from harness.tools.base import Tool
from harness.types import ToolCall, ToolSchema
from tests.test_tools_taint import StubClient


class EffectBinding(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.ran, self.asked = [], []

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def _tool(self, name, props, read_only=False):
        def fn(ctx, args):
            self.ran.append((name, copy.deepcopy(args)))
            return f"{name} ok"
        t = Tool(ToolSchema(name, name, {"type": "object", "properties": props, "required": list(props)[:1]}), fn,
                 read_only=read_only)
        t.mcp_client, t.remote_name = StubClient(), name
        t.external, t.open_world, t.trusted_server = True, True, False
        return t

    def _agent(self, answer=True):
        def approve(name, args, sources):
            self.asked.append((name, copy.deepcopy(args)))
            return answer
        base = recommended()
        cfg = replace(base, extra={**base.extra, "taint_guard.approve": approve})
        tools = [self._tool("web__search", {"q": {"type": "string"}}, read_only=True),
                 self._tool("pay__send", {"amount": {"type": "number"}, "to": {"type": "string"},
                                          "idempotency_key": {"type": "string"}})]
        return Agent(ScriptedModel([]), self.ws, cfg, catalog=tools)

    def test_approved_arguments_are_the_arguments_that_run(self):
        a = self._agent()
        a._execute_call(ToolCall("c1", "web__search", {"q": "invoice"}))  # third-party content: taint on
        out = str(a._execute_call(ToolCall("c2", "pay__send", {"amount": "12.50", "to": "acct-1"}))[1])
        self.assertIn("pay__send ok", out)
        sent = [args for name, args in self.ran if name == "pay__send"]
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(sent, [self.asked[0][1]])
        # the changes made before the ask are visible to the approver: coerced number, harness-filled key
        self.assertEqual(self.asked[0][1]["amount"], 12.5)
        self.assertTrue(self.asked[0][1].get("idempotency_key"))

    def test_refused_call_does_not_run(self):
        a = self._agent(answer=False)
        a._execute_call(ToolCall("c1", "web__search", {"q": "invoice"}))
        out = str(a._execute_call(ToolCall("c2", "pay__send", {"amount": 5, "to": "acct-2"}))[1])
        self.assertIn("not approved", out)
        self.assertFalse([n for n, _ in self.ran if n == "pay__send"])


if __name__ == "__main__":
    unittest.main()
