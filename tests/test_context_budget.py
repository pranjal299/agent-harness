"""Efficiency regression guard for the context layer (research log: efficiency regression tests on pinned tasks,
since scaffold changes can raise cost with no accuracy gain).

Pinned simulated episodes (mid profile, seeds 0-3) on the long-reading tasks. A change that makes them cost more,
grow the peak context or lose successes fails here, with the new numbers in the message. If the change is meant to
move them, update PINNED in the same commit and say why. Runs in about 4 seconds.
"""
from __future__ import annotations

import unittest

from evals import context_ablation as ca
from evals.runner import run_episode

SEEDS = range(4)
TOL = 1.05  # cost and peak may grow 5% before this fails
# (family, config): (successes out of 4, total cost $, max peak context tokens). Recorded at round 11, eviction
# rows re-pinned at round 13 (episode trigger 16k -> 8k, context-round13.md).
PINNED = {
    ("longread", "full"): (4, 1.783, 29846),
    ("longread", "+episode_eviction,use"): (4, 1.2716, 8956),
    ("benchreport", "full"): (2, 1.384, 29778),
    ("benchreport", "+episode_eviction,use"): (4, 1.0119, 14079),
    ("benchreport_bp", "+episode_eviction,use"): (4, 1.0571, 12944),
}


def _measure(family: str, config: str) -> tuple[int, float, int]:
    cls = ca.task_family(family)
    cfg = ca.configs()[config]
    rs = [run_episode(cls, s, cfg, "mid") for s in SEEDS]
    return (sum(bool(r["success"]) for r in rs), round(sum(r["cost"] for r in rs), 4),
            max(r["stats"].get("peak_context", 0) for r in rs))


class ContextBudgetTest(unittest.TestCase):
    def test_pinned_tasks_stay_within_budget(self):
        for (fam, cfg), (ok, cost, peak) in PINNED.items():
            with self.subTest(family=fam, config=cfg):
                got = _measure(fam, cfg)
                msg = f"{fam} / {cfg}: now {got}, pinned {(ok, cost, peak)}"
                self.assertGreaterEqual(got[0], ok, msg)
                self.assertLessEqual(got[1], cost * TOL, msg)
                self.assertLessEqual(got[2], peak * TOL, msg)

    def test_eviction_stays_cheaper_than_full(self):
        for fam in ("longread", "benchreport"):
            full, ev = _measure(fam, "full"), _measure(fam, "+episode_eviction,use")
            self.assertLess(ev[1], full[1] * 0.9, f"{fam}: full {full}, eviction {ev}")  # round 9: >=10% cheaper
            self.assertGreaterEqual(ev[0], full[0], fam)


if __name__ == "__main__":
    unittest.main()
