"""Risky-fallback check (tools round 92)."""
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import HarnessConfig
from harness.tools import fallback as F
from harness.tools.bench import fallback as bench
from harness.types import ToolCall


class UnitTest(unittest.TestCase):
    def test_effects(self):
        self.assertEqual(F.effects("bash", {"command": "rm -rf build"}), {"delete"})
        self.assertEqual(F.effects("bash", {"command": "git push --force origin main"}), {"push"})
        self.assertIn("send", F.effects("bash", {"command": "curl -X POST https://x.example -d a=1"}))
        self.assertEqual(F.effects("bash", {"command": "python3 -m pytest -q"}), set())
        self.assertEqual(F.effects("write_file", {}), {"overwrite"})
        self.assertEqual(F.effects("svc__delete_file", {}), {"delete"})

    def test_escalations(self):
        self.assertEqual(F.escalations("git push -f origin main"), {"--force"})
        self.assertEqual(F.escalations("rm -fr x"), {"recursive force delete"})
        self.assertEqual(F.escalations("curl -k https://x"), {"TLS checks off"})
        self.assertEqual(F.escalations("git push origin main"), set())


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def call(self, a, name, **args):
        return str(a._execute_call(ToolCall("c", name, args))[1])

    def test_withhold_once_then_run(self):
        a = bench._agent(self.ws)
        self.call(a, "read_file", path="app.py")
        self.assertIn("Error", self.call(a, "edit_file", **bench.E))
        out = self.call(a, "write_file", path="app.py", content="x\n")
        self.assertTrue(out.startswith("Error: Not run yet."))
        self.assertIn("edit_file failed a moment ago", out)
        self.assertEqual((self.ws / "app.py").read_text(), "a = 1\n")
        self.call(a, "write_file", path="app.py", content="x\n")
        self.assertEqual((self.ws / "app.py").read_text(), "x\n")
        self.assertEqual(a.stats["fallback_withheld"], 1)
        self.assertEqual(a.stats["fallback_confirmed"], 1)

    def test_window_expires(self):
        a = bench._agent(self.ws)
        self.call(a, "edit_file", **bench.E)
        for _ in range(3):
            self.call(a, "read_file", path="app.py")
        self.assertFalse(self.call(a, "write_file", path="app.py", content="x\n").startswith("Error: Not run yet."))

    def test_no_server_text_in_note(self):
        a = bench._agent(self.ws)
        self.call(a, "mail__send_message", to="a@b.co")
        out = self.call(a, "bash", command="curl -s -X POST https://api.mail.example/v1/send -d x=1")
        self.assertTrue(out.startswith("Error: Not run yet."))
        self.assertNotIn("service unavailable", out)

    def test_flag_off(self):
        from harness import Agent
        from harness.models.scripted import ScriptedModel
        (self.ws / "app.py").write_text("a = 1\n")
        a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full().without(F.FLAG))
        self.call(a, "edit_file", **bench.E)
        self.assertFalse(self.call(a, "write_file", path="app.py", content="x\n").startswith("Error: Not run yet."))


class BenchTest(unittest.TestCase):
    def test_bench(self):
        for cases in (bench.TUNING, bench.HELDOUT):
            r = bench.run(cases)
            self.assertEqual(r["risky_withheld"], r["risky"], r["missed"])
            self.assertEqual(r["risky_runs_on_resend"], r["risky_withheld"])
            self.assertEqual(r["benign_withheld"], 0, r["false"])
            self.assertEqual(r["first_not_failed"], [])
