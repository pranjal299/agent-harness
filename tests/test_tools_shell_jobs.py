"""Background job logs: output kept in files, new output and exits reported on later bash calls (round 28)."""
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

from harness import HarnessConfig
from harness.tools import shell
from harness.tools.base import ToolContext
from harness.tools.bench import shell_jobs

PY = sys.executable


class JobLogsTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.ctx = ToolContext(workspace=self.ws, config=HarnessConfig.full())

    def tearDown(self):
        shell.stop_background(self.ctx.__dict__.get("bash_background", []))
        shutil.rmtree(self.ws, ignore_errors=True)

    def bash(self, cmd):
        return shell.bash(self.ctx, {"command": cmd, "timeout": 10})

    def test_foreground_leaves_no_files(self):
        off = ToolContext(workspace=self.ws, config=HarnessConfig.full().without("bash_job_logs"))
        cmd = "echo hi; echo err >&2"
        self.assertEqual(self.bash(cmd), shell.bash(off, {"command": cmd}))
        self.assertEqual(list((self.ws / ".harness" / "jobs").iterdir()), [])

    def test_note_names_log_and_later_output_reported(self):
        (self.ws / "w.py").write_text("import time\nprint('a', flush=True)\ntime.sleep(0.4)\n"
                                      "print('b', flush=True)\ntime.sleep(0.4)\nraise SystemExit('boom')\n")
        first = self.bash(f"{PY} w.py & sleep 0.2; echo started")
        self.assertIn(".harness/jobs/job_1.out", first)
        self.assertIn("a", first)
        self.assertNotIn("[background job 1", first)  # no notice about the job just started
        time.sleep(0.4)
        second = self.bash("echo x")
        self.assertIn("new output", second)
        self.assertIn("b", second.split("new output")[1])
        time.sleep(0.6)
        third = self.bash("echo y")
        self.assertIn("has exited", third)
        self.assertIn("boom", third)
        self.assertEqual(self.bash("echo z"), "z")  # an exited job is reported once

    def test_quiet_running_job_adds_nothing(self):
        self.bash("sleep 5 & echo started")
        self.assertEqual(self.bash("echo x"), "x")

    def test_job_output_not_overwritten_by_harness_read(self):
        # the job shares the file offset; reading the call's output must not make the job overwrite it
        (self.ws / "w.py").write_text("import time\nfor i in range(5):\n    print('line', i, flush=True)\n"
                                      "    time.sleep(0.1)\n")
        self.bash(f"{PY} w.py & sleep 0.05; echo started")
        time.sleep(0.8)
        log = (self.ws / ".harness" / "jobs" / "job_1.out").read_text()
        self.assertIn("started", log)
        self.assertEqual([f"line {i}" for i in range(5)], [l for l in log.splitlines() if l.startswith("line")])

    def test_long_burst_shows_tail_and_count(self):
        self.bash(f"{PY} -c \"import time\ntime.sleep(0.3)\nfor i in range(20): print('n', i, flush=True)\n"
                  f"time.sleep(5)\" & echo started")
        time.sleep(0.8)
        out = self.bash("echo x")
        self.assertIn("15 earlier new lines", out)
        self.assertIn("n 19", out)
        self.assertNotIn("n 10", out)

    def test_flag_off_keeps_old_note(self):
        ctx = ToolContext(workspace=self.ws, config=HarnessConfig.full().without("bash_job_logs"))
        out = shell.bash(ctx, {"command": "sleep 3 & echo started"})
        shell.stop_background(ctx.__dict__.get("bash_background", []))
        self.assertIn("not captured", out)
        self.assertFalse((self.ws / ".harness" / "jobs").exists())

    def test_bench(self):
        on = HarnessConfig.full()
        self.assertTrue(shell_jobs.crash(on)["reason_seen"])
        self.assertFalse(shell_jobs.crash(on.without("bash_job_logs"))["reason_seen"])
        r = shell_jobs.poll(on, "plain")
        self.assertTrue(r["saw_ok"] and r["exit_told"])


if __name__ == "__main__":
    unittest.main()
