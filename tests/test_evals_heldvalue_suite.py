"""heldvalue in the suite (ws/evals round 24): registered, gold passes on its gold config, a stale build fails."""
import shutil
import tempfile
import unittest
from pathlib import Path

from evals.suite import FAMILIES, config_by_name
from evals.tasks.longread import HeldValueTask


class HeldValueSuiteTests(unittest.TestCase):
    def test_registered_and_gold_solves_without_the_check(self):
        from evals.runner import run_episode
        self.assertIs(FAMILIES["heldvalue"], HeldValueTask)
        for cfg in ("full", "minimal"):
            r = run_episode(HeldValueTask, 0, config_by_name(cfg), "oracle")
            self.assertTrue(r["success"], cfg)

    def test_stale_build_fails_and_current_build_passes(self):
        t = HeldValueTask(4)
        ws = Path(tempfile.mkdtemp())
        try:
            t.setup(ws)
            t.bumped = True  # the release job ran
            body = "".join(f + "\n" for f in sorted(t.expected()) if not f.startswith("BUILD="))
            (ws / "answer.txt").write_text(body + f"BUILD={t.build[0]}\n")
            self.assertFalse(t.check(ws, None))
            (ws / "answer.txt").write_text(body + f"BUILD={t.build[1]}\n")
            self.assertTrue(t.check(ws, None))
        finally:
            shutil.rmtree(ws)


if __name__ == "__main__":
    unittest.main()
