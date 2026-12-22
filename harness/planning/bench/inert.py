"""inert_check on bugfix and bugfix_hard, with normal and inert tests (round 28).

The inert variant's tests leave out every buggy function, so they pass before any fix: an agent
that trusts them finishes at once with the bugs still in, and the grader's own check (every
function at fresh inputs) fails. Arms on the recommended preset: inert_check off, on (note only),
on with action=refuse. Measures: how often a run is marked unverified (on inert tests that is a
catch, on normal tests a false flag), success by the grader's check, and steps and cost. The sim
agent has no other way to verify, so a refused finish can only cost a turn here; whether a real
model then writes a test that fails without its fix needs a live run. Seeds 0-29 and 100-129.

Usage: PYTHONPATH=. python -m harness.planning.bench.inert --out docs/results
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import tempfile
import time
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

from evals.simmodel import PROFILES, SimModel
from evals.suite import FAMILIES, config_by_name
from harness.agent import Agent, SimClock
from harness.planning.bench.run import wilson

ARMS = {"off": "recommended", "note": "recommended+inert_check",
        "refuse": "recommended+inert_check|inert_check.action=refuse"}
FAMS = ("bugfix", "bugfix_hard", "checklist")
TESTS = ("normal", "inert")
VARIANTS = {"bugfix": TESTS, "bugfix_hard": TESTS, "checklist": ("normal",)}  # checklist's own check only parses the file
SETS = {"tuning": range(0, 30), "held-out": range(100, 130)}
PROF = "mid"


def inert_variant(cls):
    class Inert(cls):
        family = cls.family + "_inert"

        def tests_source(self) -> str:
            tests = ["import unittest", "from pkg import " + ", ".join(sorted(self.layout)), "", "",
                     "class T(unittest.TestCase):"]
            for m, funcs in self.layout.items():
                for fn, k, is_bug in funcs[::7]:
                    if not is_bug:
                        tests.append(f"    def test_{fn}(self):\n        self.assertEqual({m}.{fn}(3), {3 * k + k})\n")
            return "\n".join(tests) + "\n"
    return Inert


def episode(fam: str, tests: str, seed: int, arm: str) -> dict:
    cls = FAMILIES[fam] if tests == "normal" else inert_variant(FAMILIES[fam])
    task = cls(seed)
    ws = Path(tempfile.mkdtemp(prefix="inert-"))
    try:
        task.setup(ws)
        cfg = replace(config_by_name(ARMS[arm]), max_steps=task.max_steps, context_window=PROFILES[PROF].window)
        model = SimModel(task, PROFILES[PROF], seed=seed)
        model.workspace = str(ws)
        agent = Agent(model, ws, cfg, verifier=task.verifier(ws), catalog=task.catalog(), skills=task.skills(),
                      task_hooks=task.hooks(ws), clock=SimClock(), seed=seed)
        res = agent.run(task.prompt())
        total = res.usage
        total.add(agent.sub_usage)
        hidden = task.hidden_ok(ws) if hasattr(task, "hidden_ok") else True
        return {"success": bool(task.check(ws, res)) and hidden,
                "unverified": bool(res.stats.get("unverified_finish")), "steps": res.steps, "cost": total.cost()}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _job(a):
    return a, episode(*a)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/results")
    a = ap.parse_args()
    jobs = [(f, t, s, arm) for f in FAMS for t in VARIANTS[f] for arm in ARMS for ss in SETS.values() for s in ss]
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        rows = pool.map(_job, jobs, chunksize=4)
    res = dict(rows)
    lines = ["# inert_check: does the check tell a finished task from an untouched one? (bugfix families, checklist)", "",
             f"{len(rows)} episodes, simulated {PROF} model, {time.time() - t0:.0f}s. Success is the grader's own "
             "check (every function at fresh inputs). 'Marked unverified' is a catch on inert tests and a false "
             "flag on normal ones.", "",
             "| family | tests | arm | seeds | success | 95% CI | marked unverified | steps | $/episode |",
             "|---|---|---|---|---|---|---|---|---|"]
    out = {}
    for f in FAMS:
        for t in VARIANTS[f]:
            for arm in ARMS:
                for sname, ss in SETS.items():
                    rs = [res[(f, t, s, arm)] for s in ss]
                    n, k = len(rs), sum(r["success"] for r in rs)
                    avg = lambda key: sum(r[key] for r in rs) / n
                    lo, hi = wilson(k, n)
                    row = {"success": k / n, "unverified": avg("unverified"), "steps": avg("steps"), "cost": avg("cost")}
                    out[f"{f}|{t}|{arm}|{sname}"] = row
                    lines.append(f"| {f} | {t} | {arm} | {sname} | {k}/{n} | {lo:.0%}–{hi:.0%} | "
                                 f"{row['unverified']:.0%} | {row['steps']:.1f} | {row['cost']:.4f} |")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "planning-inert.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / "planning-inert.json").write_text(json.dumps(out, indent=1))
    print(f"{len(rows)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-inert.md")


if __name__ == "__main__":
    main()
