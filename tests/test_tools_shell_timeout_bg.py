"""Timed-out bash commands move to the background instead of being killed (tools round 33)."""
import shutil
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import shell
from harness.types import ToolCall


class TimeoutBackgroundTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shell.stop_background()
        shutil.rmtree(self.ws, ignore_errors=True)

    def agent(self, on=True, **extra):
        base = HarnessConfig.full()
        cfg = base if on else base.without("bash_timeout_background")
        cfg = replace(cfg, extra={**cfg.extra, **extra})
        return Agent(ScriptedModel([]), self.ws, cfg)

    def bash(self, a, cmd, timeout=None):
        args = {"command": cmd} if timeout is None else {"command": cmd, "timeout": timeout}
        return str(a._execute_call(ToolCall("c", "bash", args))[1])

    def test_flag_off_kills(self):
        a = self.agent(on=False)
        out = self.bash(a, "echo start; sleep 3; echo end", timeout=1)
        self.assertIn("timed out", out)

    def test_moved_job_reports_output_and_exit_code(self):
        a = self.agent()
        out = self.bash(a, "echo start; sleep 1.5; echo end; exit 3", timeout=1)
        self.assertIn("start", out)
        self.assertIn("moved to the background as job", out)
        time.sleep(1.2)
        note = self.bash(a, "true")
        self.assertIn("has exited with exit code 3", note)
        self.assertIn("end", note)
        self.assertIn("has exited", note)
        self.assertNotIn("has exited", self.bash(a, "true"))  # reported once

    def test_cap_on_moved_jobs(self):
        a = self.agent(**{"bash_timeout_background.max_jobs": 1})
        self.assertIn("moved", self.bash(a, "sleep 30; true", timeout=1))
        self.assertIn("timed out", self.bash(a, "sleep 30; true", timeout=1))

    def test_stop_background_ends_moved_jobs(self):
        a = self.agent()
        self.bash(a, "sleep 30", timeout=1)
        self.assertEqual(shell.stop_background(), 1)

    def test_needs_job_logs(self):
        base = HarnessConfig.full().with_("bash_timeout_background").without("bash_job_logs")
        a = Agent(ScriptedModel([]), self.ws, base)
        self.assertIn("timed out", self.bash(a, "sleep 3", timeout=1))


if __name__ == "__main__":
    unittest.main()
