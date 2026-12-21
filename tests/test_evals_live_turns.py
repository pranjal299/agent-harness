"""The live runner must run follow-up turns and grade done claims like the simulated runner.

No network: the "live" model here is the oracle SimModel, passed to run_live.run_one.
"""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from evals import run_live
from evals.simmodel import PROFILES, SimModel
from evals.suite import FAMILIES
from harness.config import HarnessConfig


def _run(family: str, seed: int = 0, cfg=None):
    task_cls = FAMILIES[family]
    task = task_cls(seed)
    ws = Path(tempfile.mkdtemp(prefix="live-test-"))
    sim = SimModel(task, PROFILES["oracle"], seed=seed)
    sim.workspace = str(ws)
    real = tempfile.mkdtemp

    def mkdtemp(*a, **k):  # only the live runner's workspace; harness scratch folders stay real (lead round 25)
        return str(ws) if str(k.get("prefix", "")).startswith("live-") else real(*a, **k)

    with mock.patch.object(run_live.tempfile, "mkdtemp", mkdtemp):
        return run_live.run_one(sim, lambda s: task, seed, cfg or HarnessConfig.full())


class LiveTurnsTest(unittest.TestCase):
    def test_rulekeep_reaches_turn_two_and_passes(self):
        r = _run("rulekeep")
        self.assertTrue(r["task"].get("turn2_reached"), r["task"])
        self.assertTrue(r["success"], r)

    def test_claims_are_graded(self):
        r = _run("bugfix")
        self.assertIn("claims", r)
        self.assertGreaterEqual(r["claims"]["n"], 1)
        self.assertTrue(r["claims"]["first_correct"])

    def test_single_turn_task_unchanged(self):
        r = _run("needle")
        self.assertTrue(r["success"])
        self.assertIn("task", r)


if __name__ == "__main__":
    unittest.main()
