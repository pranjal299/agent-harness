"""bash timeouts kill the whole process group and keep the output tail (tools round 22)."""
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

from harness import HarnessConfig
from harness.tools.base import ToolContext, ToolError
from harness.tools.bench import shell_timeouts
from harness.tools.shell import bash

PY = sys.executable


class ShellTimeoutTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        # these cover the kill path; round 33's bash_timeout_background moves timed-out commands instead
        self.on = ToolContext(workspace=self.ws, config=HarnessConfig.full().without("bash_timeout_background"))
        self.off = ToolContext(workspace=self.ws, config=HarnessConfig.full().without("bash_timeout_cleanup"))

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_normal_commands_unchanged(self):
        for cmd in ("echo hi", "echo oops >&2; exit 3", "true"):
            self.assertEqual(bash(self.on, {"command": cmd}), bash(self.off, {"command": cmd}))
        self.assertIn("[exit code 3]", bash(self.on, {"command": "exit 3"}))

    def test_timeout_shows_tail_and_kills_children(self):
        cmd = (f"{PY} -u -c \"import time\nfor i in range(100): print('line', i)\n"
               f"time.sleep(1.5); open('ghost.txt','w').write('x')\"")
        with self.assertRaises(ToolError) as e:
            bash(self.on, {"command": cmd, "timeout": 1})
        msg = str(e.exception)
        self.assertIn("stopped with all its child processes", msg)
        self.assertIn("line 99", msg)
        self.assertNotIn("line 69\n", msg)  # only the last 30 lines
        time.sleep(1.0)
        self.assertFalse((self.ws / "ghost.txt").exists())

    def test_timeout_with_no_output(self):
        with self.assertRaises(ToolError) as e:
            bash(self.on, {"command": f"{PY} -c \"import time; time.sleep(5)\"", "timeout": 1})
        self.assertIn("It printed nothing first.", str(e.exception))

    def test_flag_off_keeps_old_message(self):
        with self.assertRaises(ToolError) as e:
            bash(self.off, {"command": "sleep 2", "timeout": 1})
        self.assertNotIn("child processes", str(e.exception))

    def test_bench(self):
        r = shell_timeouts.case_results(HarnessConfig.full().without("bash_timeout_background"))
        self.assertTrue(r["names_hung_test"])
        self.assertFalse(r["ghost_write"])
        self.assertEqual(r["orphans"], 0)


if __name__ == "__main__":
    unittest.main()


class ShellBackgroundTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.ctx = ToolContext(workspace=self.ws, config=HarnessConfig.full())

    def tearDown(self):
        from harness.tools import shell
        shell.stop_background(self.ctx.__dict__.get("bash_background", []))
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_background_job_returns_and_is_stopped(self):
        from harness.tools import shell
        t0 = time.monotonic()
        out = bash(self.ctx, {"command": f"{PY} -c \"import time; time.sleep(30)\" & echo started", "timeout": 5})
        self.assertLess(time.monotonic() - t0, 3)
        self.assertIn("started", out)
        self.assertIn("background job still running", out)
        (pgid,) = self.ctx.bash_background
        self.assertTrue(shell._group_alive(pgid))
        self.assertEqual(shell.stop_background([pgid]), 1)
        time.sleep(0.2)
        self.assertFalse(shell._group_alive(pgid))

    def test_no_note_without_background_job(self):
        out = bash(self.ctx, {"command": "echo plain"})
        self.assertEqual(out, "plain")
        self.assertNotIn("bash_background", self.ctx.__dict__)

    def test_stdin_is_closed(self):
        self.assertEqual(bash(self.ctx, {"command": "cat", "timeout": 3}), "[no output, exit code 0]")

    def test_flag_off_times_out(self):
        ctx = ToolContext(workspace=self.ws, config=HarnessConfig.full().without("bash_background_ok"))
        with self.assertRaises(ToolError):
            bash(ctx, {"command": f"{PY} -c \"import time; time.sleep(30)\" & echo started", "timeout": 1})

    def test_bench_default(self):
        from harness.tools.bench import shell_background
        r = shell_background.episode(HarnessConfig.full())
        self.assertTrue(r["start_ok"] and r["reached"])
        self.assertFalse(r["left_running"])
