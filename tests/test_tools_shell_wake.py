"""A bare sleep ends when a background job exits (tools round 34)."""
import shutil
import tempfile
import time
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import shell
from harness.types import ToolCall


class SleepWakeTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shell.stop_background()
        shutil.rmtree(self.ws, ignore_errors=True)

    def bash(self, a, cmd, **kw):
        return str(a._execute_call(ToolCall("c", "bash", {"command": cmd, **kw}))[1])

    def agent(self, cfg=None):
        return Agent(ScriptedModel([]), self.ws, cfg or HarnessConfig.full())

    def test_sleep_ends_when_job_exits(self):
        a = self.agent()
        self.bash(a, "(sleep 1; echo done) &")
        t0 = time.monotonic()
        out = self.bash(a, "sleep 20")
        took = time.monotonic() - t0
        self.assertLess(took, 5)
        self.assertIn("stopped early", out)
        self.assertIn("has exited", out)
        self.assertIn("done", out)

    def test_moved_job_exit_code_after_wake(self):
        a = self.agent()
        self.assertIn("sleep 60", self.bash(a, "sleep 2; echo ok; exit 2", timeout=1))
        t0 = time.monotonic()
        out = self.bash(a, "sleep 60")
        self.assertLess(time.monotonic() - t0, 5)
        self.assertIn("exit code 2", out)

    def test_plain_sleep_without_jobs_runs_normally(self):
        a = self.agent()
        out = self.bash(a, "sleep 0.2")
        self.assertNotIn("slept", out)

    def test_full_sleep_when_nothing_exits(self):
        a = self.agent()
        self.bash(a, "sleep 30 &")
        out = self.bash(a, "sleep 0.5")
        self.assertIn("no background job exited", out)

    def test_not_a_bare_sleep(self):
        a = self.agent()
        self.bash(a, "(sleep 1) &")
        t0 = time.monotonic()
        self.bash(a, "sleep 2 && echo x")
        self.assertGreater(time.monotonic() - t0, 1.9)

    def test_sleep_capped_by_call_timeout(self):
        a = self.agent()
        self.bash(a, "(sleep 5) &")
        t0 = time.monotonic()
        out = self.bash(a, "sleep 30", timeout=1)
        self.assertLess(time.monotonic() - t0, 3)
        self.assertIn("the call's timeout", out)

    def test_flag_off(self):
        a = self.agent(HarnessConfig.full().without("bash_sleep_wakes"))
        self.bash(a, "(sleep 0.3) &")
        t0 = time.monotonic()
        self.bash(a, "sleep 1.5")
        self.assertGreater(time.monotonic() - t0, 1.4)


if __name__ == "__main__":
    unittest.main()
