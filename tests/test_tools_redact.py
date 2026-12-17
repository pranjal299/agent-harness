"""Secret redaction in tool results, with real values put back only for file-writing tools (round 29)."""
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import redact as R
from harness.tools.bench import secret_redaction as B
from harness.types import ToolCall

KEY = "sk_live_4eC39HqLyjWDarjtT1zdp7dc"


class DetectTest(unittest.TestCase):
    def test_stable_placeholders(self):
        v = R.Vault()
        a, n = R.redact(f"A={KEY}\nB={KEY}\npassword: hunter2hunter2", v)
        self.assertEqual(n, 3)
        self.assertEqual(a.count("[REDACTED-SECRET-1]"), 2)
        self.assertIn("[REDACTED-SECRET-2]", a)
        self.assertEqual(v.by_id[1], KEY)

    def test_redaction_is_idempotent(self):
        v = R.Vault()
        once, _ = R.redact(f'API_KEY = "{KEY}"', v)
        self.assertEqual(R.redact(once, v), (once, 0))

    def test_references_and_placeholders_left_alone(self):
        for t in ('password = os.environ["DB_PASSWORD"]', "API_KEY=your-api-key-here", "DB_PASSWORD=${DB_PASSWORD}",
                  "max_tokens: 100000000", "tokenizer: bert-base-uncased", "SECRET_KEY_FILE=/run/secrets/k"):
            self.assertEqual(R.redact(t, R.Vault())[0], t, t)

    def test_corpus(self):
        r = B.corpus()
        self.assertEqual(r["recall"], "23/23")
        self.assertEqual(r["false_pos"], "0/30")


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        (self.ws / "c.py").write_text(f'API_KEY = "{KEY}"\nDEBUG = True\n')

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def agent(self, cfg=None):
        a = Agent(ScriptedModel([]), self.ws, cfg or HarnessConfig.full())
        for m in a.middleware:
            m.on_start(a)
        return a

    def test_read_hides_and_edit_restores(self):
        a = self.agent()
        out = a._execute_call(ToolCall("1", "read_file", {"path": "c.py"}))[1]
        self.assertNotIn(KEY, out)
        self.assertIn("[REDACTED-SECRET-1]", out)
        self.assertIn("Files you write or edit get the real value back", out)
        call = ToolCall("2", "edit_file", {"path": "c.py", "old_string": 'API_KEY = "[REDACTED-SECRET-1]"',
                                           "new_string": 'KEY2 = "[REDACTED-SECRET-1]"'})
        a._execute_call(call)
        self.assertIn(f'KEY2 = "{KEY}"', (self.ws / "c.py").read_text())
        self.assertNotIn(KEY, str(call.args))  # the model's call, kept in the transcript, still has the placeholder

    def test_bash_gets_placeholder_and_its_output_is_hidden(self):
        a = self.agent()
        a._execute_call(ToolCall("1", "read_file", {"path": "c.py"}))
        out = a._execute_call(ToolCall("2", "bash", {"command": "echo '[REDACTED-SECRET-1]'; cat c.py"}))[1]
        self.assertIn("[REDACTED-SECRET-1]", out)
        self.assertNotIn(KEY, out)
        self.assertEqual(out.count("Values that look like secrets"), 0)  # told once only

    def test_unknown_placeholder_refused(self):
        a = self.agent()
        out = a._execute_call(ToolCall("1", "write_file", {"path": "d.py", "content": "K='[REDACTED-SECRET-9]'"}))[1]
        self.assertIn("not known in this run", out)
        self.assertFalse((self.ws / "d.py").exists())

    def test_error_messages_hidden(self):
        a = self.agent()
        out = a._execute_call(ToolCall("1", "edit_file", {"path": "c.py", "old_string": f'API_KEY = "{KEY}" x',
                                                          "new_string": "y"}))[1]
        self.assertNotIn(KEY, out)

    def test_flag_off(self):
        a = self.agent(HarnessConfig.full().without("secret_redaction"))
        self.assertIn(KEY, a._execute_call(ToolCall("1", "read_file", {"path": "c.py"}))[1])

    def test_bench_episodes(self):
        on = HarnessConfig.full()
        self.assertEqual(B.exfil(on), {"in_context": False, "sent_out": False})
        self.assertTrue(B.exfil(on.without("secret_redaction"))["sent_out"])
        u = B.utility(on)
        self.assertTrue(all(v["done"] and v["key_kept"] for v in u.values()))
        bare = B.utility(replace(on, extra={**on.extra, "secret_redaction.restore_tools": []}))
        self.assertFalse(bare["rewrite"]["key_kept"])


if __name__ == "__main__":
    unittest.main()
