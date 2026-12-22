"""run_budget: a spend limit shared by the run and its helpers (round 29).

Families: planfan (the lead hands six reads to helpers) and bugfix_hard (one agent), mid profile,
seeds 0-29 and 100-129. Each episode's limit is a share (0.5, 0.75, 1.0, 1.5) of the median cost
of the unlimited run on the same family. Arms: no limit; posthoc (end at the first turn that starts
past the limit); reserve with the adaptive output allowance (default); reserve with the full
max_tokens allowance. Measures: success, runs that ended over the limit and by how much, and the
budget left unused when a run was stopped (how cautious the reservation is). The sim runs helpers
one after another, so the overshoot of parallel helpers passing the check together is shown by a
unit test (RunBudgetTest), not here.

Usage: PYTHONPATH=. python -m harness.planning.bench.budget --out docs/results
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import tempfile
import time
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

from evals.simmodel import PROFILES, SimModel
from evals.suite import FAMILIES, config_by_name
from harness.agent import Agent, SimClock
from harness.planning.bench.run import wilson

FAMS = ("planfan", "bugfix_hard")
SHARES = (0.5, 0.75, 1.0, 1.5)
ARMS = {"posthoc": "run_budget.mode=posthoc", "reserve": "run_budget.mode=reserve",
        "reserve, full allowance": "run_budget.mode=reserve|run_budget.reserve_output=max"}
SEEDS = list(range(0, 30)) + list(range(100, 130))
PROF = "mid"


def episode(fam: str, seed: int, arm: str | None, limit: float | None) -> dict:
    task = FAMILIES[fam](seed)
    ws = Path(tempfile.mkdtemp(prefix="budget-"))
    try:
        task.setup(ws)
        name = "recommended" + (f"+run_budget|run_budget.usd={limit}|{ARMS[arm]}" if arm else "")
        cfg = replace(config_by_name(name), max_steps=task.max_steps, context_window=PROFILES[PROF].window)
        model = SimModel(task, PROFILES[PROF], seed=seed)
        model.workspace = str(ws)
        agent = Agent(model, ws, cfg, verifier=task.verifier(ws), catalog=task.catalog(), skills=task.skills(),
                      task_hooks=task.hooks(ws), clock=SimClock(), seed=seed)
        res = agent.run(task.prompt())
        ok = bool(task.check(ws, res)) and (task.hidden_ok(ws) if hasattr(task, "hidden_ok") else True)
        return {"success": ok, "cost": res.usage.cost(), "stopped": bool(res.stats.get("budget_stops"))}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _job(a):
    return a, episode(*a)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/results")
    a = ap.parse_args()
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        base = dict(pool.map(_job, [(f, s, None, None) for f in FAMS for s in SEEDS], chunksize=4))
        med = {f: statistics.median(base[(f, s, None, None)]["cost"] for s in SEEDS) for f in FAMS}
        jobs = [(f, s, arm, round(sh * med[f], 6)) for f in FAMS for sh in SHARES for arm in ARMS for s in SEEDS]
        res = dict(pool.map(_job, jobs, chunksize=4))
    lines = ["# run_budget: one spend limit for the run and its helpers (planfan, bugfix_hard)", "",
             f"{len(base) + len(res)} episodes, simulated {PROF} model, {time.time() - t0:.0f}s. Limit = share of the "
             "family's median unlimited cost. 'Over' = runs whose spend ended above the limit; 'left unused' = "
             "share of the limit not spent, averaged over runs the budget stopped.", "",
             "| family | limit | arm | success | 95% CI | stopped by budget | over the limit | worst overshoot | "
             "left unused when stopped | mean spend / limit |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    out = {"median_unlimited": med}
    for f in FAMS:
        k = sum(base[(f, s, None, None)]["success"] for s in SEEDS)
        lo, hi = wilson(k, len(SEEDS))
        lines.append(f"| {f} | none (median ${med[f]:.4f}) | no limit | {k}/{len(SEEDS)} | {lo:.0%}–{hi:.0%} | – | – | – | – | – |")
        for sh in SHARES:
            lim = round(sh * med[f], 6)
            for arm in ARMS:
                rs = [res[(f, s, arm, lim)] for s in SEEDS]
                n, k = len(rs), sum(r["success"] for r in rs)
                lo, hi = wilson(k, n)
                over = [r["cost"] / lim - 1 for r in rs if r["cost"] > lim * 1.000001]
                stopped = [r for r in rs if r["stopped"]]
                unused = statistics.mean(1 - r["cost"] / lim for r in stopped) if stopped else 0.0
                row = {"success": k / n, "stopped": len(stopped) / n, "over": len(over) / n,
                       "worst_over": max(over) if over else 0.0, "unused": unused,
                       "spend_ratio": statistics.mean(r["cost"] / lim for r in rs)}
                out[f"{f}|{sh}|{arm}"] = row
                lines.append(f"| {f} | {sh:g}x | {arm} | {k}/{n} | {lo:.0%}–{hi:.0%} | {row['stopped']:.0%} | "
                             f"{row['over']:.0%} | {row['worst_over']:+.1%} | {row['unused']:.0%} | "
                             f"{row['spend_ratio']:.2f} |")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "planning-budget.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / "planning-budget.json").write_text(json.dumps(out, indent=1))
    print(f"{len(base) + len(res)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-budget.md")


if __name__ == "__main__":
    main()
