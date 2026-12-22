"""sandbox_failure_notes (tools round 113): failures caused by the OS sandbox say which limit caused them."""
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import sandbox
from harness.tools.bench import sandbox_failures as bench
from harness.types import ToolCall

HAVE = sandbox.available()


@unittest.skipUnless(HAVE, "user namespaces not available")
class NotesTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)

    def agent(self, on=True):
        cfg = HarnessConfig.full()
        cfg.extra["bash_os_sandbox.mode"] = "always"
        if not on:
            cfg = cfg.without("sandbox_failure_notes")
        return Agent(ScriptedModel([]), self.ws, cfg)

    def bash(self, a, cmd):
        return str(a._execute_call(ToolCall("c", "bash", {"command": cmd}))[1])

    def test_read_only_note_once_then_short(self):
        (self.ws / "w.py").write_text("open('/opt/hb-test.txt', 'w')\n")
        a = self.agent()
        out = self.bash(a, "python3 w.py")
        self.assertIn("everything outside the workspace and /tmp is read-only", out)
        self.assertIn("If the task needs it, say so", out)
        out = self.bash(a, "python3 w.py")
        self.assertIn("Sandbox limit again (read-only file system)", out)
        self.assertEqual(a.stats["sandbox_explained"], 2)

    def test_no_note_for_ordinary_failures_or_flag_off_or_unsandboxed(self):
        a = self.agent()
        self.assertNotIn("[harness] Note:", self.bash(a, "cat missing.txt"))
        (self.ws / "w.py").write_text("open('/opt/hb-test.txt', 'w')\n")
        self.assertNotIn("[harness] Note:", self.bash(self.agent(on=False), "python3 w.py"))
        plain = Agent(ScriptedModel([]), self.ws, HarnessConfig.full())  # mode tainted, nothing read: no sandbox
        self.assertNotIn("sandbox", self.bash(plain, "cat missing.txt"))

    def test_bench(self):
        r = bench.run()
        self.assertEqual(r["off"]["named_right"], [])
        self.assertEqual(len(r["on"]["named_right"]), r["on"]["sandbox_failures"])
        self.assertEqual(r["on"]["wrong_notes"], [])


if __name__ == "__main__":
    unittest.main()
