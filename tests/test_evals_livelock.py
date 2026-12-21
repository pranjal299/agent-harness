"""Forced compaction livelock (evals/tasks/livelock.py)."""
import shutil
import tempfile
import unittest
from pathlib import Path

from evals.runner import run_episode
from evals.simmodel import PROFILES
from evals.suite import EXTRA_FAMILIES, FAMILIES, config_by_name
from evals.tasks.livelock import N_LIMITS, PATH, LivelockTask
from harness import tokens


class LivelockTaskTests(unittest.TestCase):
    def test_runnable_by_name_but_not_in_the_suite(self):
        self.assertIs(EXTRA_FAMILIES["livelock"], LivelockTask)
        self.assertNotIn("livelock", FAMILIES)

    def test_file_is_sized_past_the_trigger_and_holds_the_block_once(self):
        for prof in ("weak", "mid"):
            t = LivelockTask(3)
            t.set_window(PROFILES[prof].window)
            ws = Path(tempfile.mkdtemp())
            try:
                t.setup(ws)
                text = (ws / PATH).read_text()
                n = tokens.count(text)
                self.assertGreater(n, 0.75 * PROFILES[prof].window)  # one whole read crosses the trigger
                self.assertLess(n, 0.9 * PROFILES[prof].window)
                for line in t.expected():
                    self.assertEqual(text.count(line + "\n"), 1)
            finally:
                shutil.rmtree(ws)

    def test_grader_needs_every_line_in_order(self):
        t = LivelockTask(1)
        ws = Path(tempfile.mkdtemp())
        try:
            (ws / "out").mkdir()
            good = t.expected()
            (ws / "out" / "limits.txt").write_text("\n".join(good) + "\n")
            self.assertTrue(t.check(ws, None))
            self.assertTrue(t.verifier(ws)()[0])
            (ws / "out" / "limits.txt").write_text("\n".join(reversed(good)) + "\n")
            self.assertFalse(t.check(ws, None))
            (ws / "out" / "limits.txt").write_text("\n".join(good[:-1]) + "\n")
            self.assertFalse(t.check(ws, None))
            self.assertFalse(t.verifier(ws)()[0])
            self.assertEqual(len(good), N_LIMITS)
        finally:
            shutil.rmtree(ws)

    def test_oracle_solves_it(self):
        for cfg in ("full", "minimal"):
            self.assertTrue(run_episode(LivelockTask, 0, config_by_name(cfg), "oracle")["success"], cfg)


if __name__ == "__main__":
    unittest.main()
