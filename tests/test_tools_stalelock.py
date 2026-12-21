"""stale_lock_cleanup (tools round 102): git locks nobody holds are cleared."""
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import stalelock
from harness.tools.bench import stale_locks as bench
from harness.types import ToolCall


@unittest.skipUnless(sys.platform.startswith("linux"), "needs /proc")
class StaleLockTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        (self.ws / ".git" / "refs" / "heads").mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_unheld_is_stale_held_is_not(self):
        lock = self.ws / ".git" / "index.lock"
        lock.write_text("")
        self.assertEqual(stalelock.stale(self.ws), [lock])
        with open(lock, "w"):
            self.assertEqual(stalelock.stale(self.ws), [])

    def test_project_lock_files_ignored(self):
        for n in ("yarn.lock", "Cargo.lock"):
            (self.ws / n).write_text("x")
        self.assertEqual(stalelock.stale(self.ws), [])

    def test_note_mode_keeps_file(self):
        lock = self.ws / ".git" / "refs" / "heads" / "main.lock"
        lock.write_text("")
        cfg = HarnessConfig.full()
        cfg = replace(cfg, extra={**cfg.extra, "stale_lock_cleanup.mode": "note"})
        a = Agent(ScriptedModel([]), self.ws, cfg)
        out = str(a._execute_call(ToolCall("c", "bash", {"command": "true"}))[1])
        self.assertIn("looks stale", out)
        self.assertTrue(lock.exists())

    def test_remove_mode_through_agent(self):
        lock = self.ws / ".git" / "index.lock"
        lock.write_text("")
        a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full())
        out = str(a._execute_call(ToolCall("c", "bash", {"command": "true"}))[1])
        self.assertIn("Removed .git/index.lock", out)
        self.assertFalse(lock.exists())
        self.assertEqual(a.stats.get("stale_locks_removed"), 1)

    def test_flag_off(self):
        lock = self.ws / ".git" / "index.lock"
        lock.write_text("")
        a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full().without("stale_lock_cleanup"))
        a._execute_call(ToolCall("c", "bash", {"command": "true"}))
        self.assertTrue(lock.exists())

    def test_bench(self):
        r = bench.run()
        self.assertEqual(len(r["on"]["recovered"]), r["on"]["faults"])
        self.assertEqual(r["off"]["recovered"], [])
        self.assertFalse(r["on"]["held_lock_removed"])
        self.assertEqual(r["on"]["project_locks_touched"], 0)
        self.assertEqual(r["on"]["plain_notes"], 0)


if __name__ == "__main__":
    unittest.main()
