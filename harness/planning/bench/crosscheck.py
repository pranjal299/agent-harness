"""Cross-check planning defaults on main's bugfix family.

Run: PYTHONPATH=. python3 -m harness.planning.bench.crosscheck --seeds 150
"""
from __future__ import annotations

import argparse
import os
from multiprocessing import Pool

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")  # stale .pyc made bugfix random (docs/proposals/tools-stale-bytecode.md on ws/tools)

from harness.config import HarnessConfig
import harness.planning  # noqa: F401
from evals.runner import run_episode
from evals.tasks.bugfix import BugfixTask

VARIANTS = {
    "full": HarnessConfig.full(),
    "-backtrack": HarnessConfig.full().without("backtrack"),
    "-todo_gate": HarnessConfig.full().without("todo_gate"),
}


def _job(a):
    name, seed, prof = a
    return name, prof, run_episode(BugfixTask, seed, VARIANTS[name], prof)["success"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=150)
    n = ap.parse_args().seeds
    jobs = [(v, s, p) for v in VARIANTS for p in ("weak", "mid", "strong") for s in range(n)]
    with Pool(8) as pool:
        res = pool.map(_job, jobs)
    for p in ("weak", "mid", "strong"):
        print(p, {v: sum(r[2] for r in res if r[0] == v and r[1] == p) for v in VARIANTS}, "of", n)


if __name__ == "__main__":
    main()
