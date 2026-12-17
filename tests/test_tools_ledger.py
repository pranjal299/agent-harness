"""Effect ledger (tools round 12)."""
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.base import Tool, ToolError
from harness.tools.ledger import EffectLedger, guarded
from harness.types import ToolSchema

SCHEMA = {"type": "object", "properties": {"to": {"type": "string"}}, "required": ["to"]}


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.sent = []

        def send(ctx, args):
            if args["to"] == "bad":
                raise ToolError("bounced")
            self.sent.append(args["to"])
            return f"sent to {args['to']}"

        self.tool = Tool(ToolSchema("mail_send", "Send an email.", SCHEMA), send)
        self.tool.external = True

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def agent(self, cfg=None, prompt="email bo"):
        a = Agent(ScriptedModel([]), self.ws, cfg or HarnessConfig.full(), catalog=[self.tool])
        a.task_prompt = prompt
        for m in a.middleware:
            m.on_start(a)
        return a

    def test_repeat_not_sent_twice(self):
        a = self.agent()
        a.execute_raw("mail_send", {"to": "bo"})
        out = a.execute_raw("mail_send", {"to": "bo"})
        self.assertEqual(self.sent, ["bo"])
        self.assertIn("not run again", out)
        self.assertIn("sent to bo", out)
        a.execute_raw("mail_send", {"to": "al"})  # other arguments go through
        self.assertEqual(self.sent, ["bo", "al"])

    def test_survives_restart(self):
        self.agent().execute_raw("mail_send", {"to": "bo"})
        b = self.agent()  # same workspace, same task: a crash-restart
        b.execute_raw("mail_send", {"to": "bo"})
        self.assertEqual(self.sent, ["bo"])
        self.assertEqual(b.stats.get("effect_dedup"), 1)

    def test_other_task_not_blocked(self):
        self.agent().execute_raw("mail_send", {"to": "bo"})
        self.agent(prompt="another request").execute_raw("mail_send", {"to": "bo"})
        self.assertEqual(self.sent, ["bo", "bo"])

    def test_cleared_after_finish(self):
        a = self.agent()
        a.execute_raw("mail_send", {"to": "bo"})
        for m in a.middleware:
            m.on_finish(a, "done")
        self.agent().execute_raw("mail_send", {"to": "bo"})
        self.assertEqual(self.sent, ["bo", "bo"])

    def test_failed_call_can_retry(self):
        a = self.agent()
        for _ in range(2):
            with self.assertRaises(ToolError):
                a.execute_raw("mail_send", {"to": "bad"})
        self.assertFalse(a.stats.get("effect_dedup"))

    def test_unknown_outcome_refused_once(self):
        a = self.agent()
        led = next(m for m in a.middleware if isinstance(m, EffectLedger))
        led._append({"key": __import__("harness.tools.ledger", fromlist=["x"]).effect_key("mail_send", {"to": "bo"}),
                     "scope": led.scope, "tool": "mail_send", "t": __import__("time").time(), "status": "requested"})
        b = self.agent()
        with self.assertRaises(ToolError) as e:
            b.execute_raw("mail_send", {"to": "bo"})
        self.assertIn("unknown", str(e.exception))
        b.execute_raw("mail_send", {"to": "bo"})
        self.assertEqual(self.sent, ["bo"])

    def test_which_tools_are_guarded(self):
        cfg = HarnessConfig.full()
        self.assertTrue(guarded(self.tool, cfg))
        ro = Tool(ToolSchema("mail_list", "List.", SCHEMA), lambda c, a: "", read_only=True)
        ro.external = True
        self.assertFalse(guarded(ro, cfg))
        idem = Tool(ToolSchema("kv_put", "Put.", SCHEMA), lambda c, a: "")
        idem.external, idem.idempotent = True, True
        self.assertTrue(guarded(idem, cfg))  # an untrusted server's hint is not believed
        idem.trusted_server = True
        self.assertFalse(guarded(idem, cfg))
        cfg.extra["effect_ledger.exempt"] = ["mail_send"]
        self.assertFalse(guarded(self.tool, cfg))
        local = Tool(ToolSchema("write_file", "Write.", SCHEMA), lambda c, a: "")
        self.assertFalse(guarded(local, HarnessConfig.full()))

    def test_flag_off(self):
        a = self.agent(HarnessConfig.full().without("effect_ledger"))
        a.execute_raw("mail_send", {"to": "bo"})
        a.execute_raw("mail_send", {"to": "bo"})
        self.assertEqual(self.sent, ["bo", "bo"])
        self.assertFalse((self.ws / ".harness" / "effects.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
