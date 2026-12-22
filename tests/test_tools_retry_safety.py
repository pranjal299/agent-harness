"""retry_safety (tools round 118): request keys on writes, and a hold after an unknown-outcome failure."""
import shutil
import tempfile
import unittest

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.base import Tool, ToolError
from harness.tools.retrysafe import unknown_outcome
from harness.types import ToolCall, ToolSchema


class RetrySafetyTest(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.ws, True)
        self.seen = []
        self.fail = ["Read timed out"]

    def tools(self, key=None):
        def create(ctx, a):
            self.seen.append(dict(a))
            if self.fail:
                raise ToolError(self.fail.pop(0))
            return "created"
        props = {"amount": {"type": "number"}}
        if key:
            props[key] = {"type": "string"}
        w = Tool(ToolSchema("pay__create", "Create.", {"type": "object", "properties": props}), create)
        r = Tool(ToolSchema("pay__list", "List.", {"type": "object", "properties": {}}), lambda c, a: "[]",
                 read_only=True)
        w.external = r.external = True
        return [w, r]

    def agent(self, tools, on=True):
        cfg = HarnessConfig.full() if on else HarnessConfig.full().without("retry_safety")
        a = Agent(ScriptedModel([]), self.ws, cfg, catalog=tools)
        for m in a.middleware:
            m.on_start(a)
        return a

    def call(self, a, name, args):
        _, out, err = a._execute_call(ToolCall("c", name, dict(args)))
        return str(out), err

    def test_key_filled_and_reused(self):
        a = self.agent(self.tools("idempotency_key"))
        self.call(a, "pay__create", {"amount": 5})
        out, err = self.call(a, "pay__create", {"amount": 5})
        self.assertFalse(err)
        self.assertEqual(len(self.seen), 2)
        self.assertTrue(self.seen[0]["idempotency_key"].startswith("agent-"))
        self.assertEqual(self.seen[0]["idempotency_key"], self.seen[1]["idempotency_key"])

    def test_model_key_left_alone(self):
        self.fail = []
        a = self.agent(self.tools("idempotency_key"))
        self.call(a, "pay__create", {"amount": 5, "idempotency_key": "mine"})
        self.assertEqual(self.seen[0]["idempotency_key"], "mine")

    def test_hold_once_then_read_lifts_it(self):
        a = self.agent(self.tools())
        self.call(a, "pay__create", {"amount": 5})
        out, err = self.call(a, "pay__create", {"amount": 5})
        self.assertTrue(err)
        self.assertIn("was not sent again", out)
        self.assertEqual(len(self.seen), 1)
        out, err = self.call(a, "pay__create", {"amount": 5})  # identical call after the note goes through
        self.assertFalse(err)
        self.assertEqual(len(self.seen), 2)

    def test_read_in_between_means_no_hold(self):
        a = self.agent(self.tools())
        self.call(a, "pay__create", {"amount": 5})
        self.call(a, "pay__list", {})
        out, err = self.call(a, "pay__create", {"amount": 5})
        self.assertFalse(err)

    def test_known_not_sent_no_hold(self):
        self.fail = ["Connection refused"]
        a = self.agent(self.tools())
        self.call(a, "pay__create", {"amount": 5})
        self.assertFalse(self.call(a, "pay__create", {"amount": 5})[1])

    def test_flag_off(self):
        a = self.agent(self.tools("idempotency_key"), on=False)
        self.call(a, "pay__create", {"amount": 5})
        self.assertNotIn("idempotency_key", self.seen[0])

    def test_classifier(self):
        for m in ("Request timed out after 30s", "HTTP 502 Bad Gateway", "socket hang up", "context deadline exceeded"):
            self.assertTrue(unknown_outcome(m), m)
        for m in ("Connection refused", "HTTP 400 invalid amount", "initialize timed out on MCP server 'x'",
                  "x was not sent: budget"):
            self.assertFalse(unknown_outcome(m), m)


if __name__ == "__main__":
    unittest.main()
