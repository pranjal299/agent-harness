"""Model step-up after a failed check, on bugfix and bugfix_hard (round 24, the lead's pick).

Arms on the recommended preset: one profile for the whole run (weak, mid, strong), and a start
on a cheaper profile that moves to a stronger one once the task's tests have refused a finish
(`verify_escalation`, after 1 failed check). The sim has one price, so cost is also shown priced
per profile, as a share of the sim price: weak 1/3, mid 1, strong 5/3 (about the ratio between a
small, a mid and a large model's list prices). Cost per solved task uses the priced cost.
Seeds 0-29 (tuning) and 100-129 (held out).

Usage: PYTHONPATH=. python -m harness.planning.bench.escalate --out docs/results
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

from evals.runner import CrashingModel
from evals.simmodel import PROFILES, SimModel
from evals.suite import FAMILIES, config_by_name
from harness.agent import Agent, SimClock
from harness.planning.bench.run import sign_test, wilson

PRICE = {"weak": 1 / 3, "mid": 1.0, "strong": 5 / 3}
ARMS = {  # name: (start profile, profile after the failed checks or None)
    "weak": ("weak", None), "mid": ("mid", None), "strong": ("strong", None),
    "weak -> strong": ("weak", "strong"), "weak -> mid": ("weak", "mid"), "mid -> strong": ("mid", "strong"),
    "weak -> strong, after 2": ("weak", "strong"), "weak -> mid, after 2": ("weak", "mid"),
}
FAMS = ("bugfix", "bugfix_hard")
SETS = {"tuning": range(0, 30), "held-out": range(100, 130)}


def _sim(task, prof, seed, ws):
    s = SimModel(task, PROFILES[prof], seed=seed)
    s.workspace = str(ws)
    return CrashingModel(s, getattr(task, "crash_at", None))


def episode(fam: str, seed: int, arm: str) -> dict:
    start, up = ARMS[arm]
    task = FAMILIES[fam](seed)
    ws = Path(tempfile.mkdtemp(prefix="esc-"))
    try:
        task.setup(ws)
        name = "recommended" + ("|+verify_escalation" if up else "")
        if arm.endswith("after 2"):
            name += "|verify_escalation.after=2"
        cfg = replace(config_by_name(name), max_steps=task.max_steps, context_window=PROFILES[start].window)
        catalog = task.catalog_for(cfg) if hasattr(task, "catalog_for") else task.catalog()
        agent = Agent(_sim(task, start, seed, ws), ws, cfg, verifier=task.verifier(ws), catalog=catalog,
                      skills=task.skills(), task_hooks=task.hooks(ws), clock=SimClock(), seed=seed)
        if up:
            agent.escalation_model = _sim(task, up, seed * 13 + 5, ws)
        res = agent.run(task.prompt())
        total = res.usage
        total.add(agent.sub_usage)
        before = getattr(agent, "escalation_usage_before", None)
        if before is not None:
            pre = before.cost()
            priced = pre * PRICE[start] + (total.cost() - pre) * PRICE[up]
        else:
            priced = total.cost() * PRICE[start]
        return {"success": bool(task.check(ws, res)), "cost": total.cost(), "priced": priced,
                "escalated": before is not None, "steps": res.steps}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _job(a):
    fam, arm, seed = a
    return fam, arm, seed, episode(fam, seed, arm)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/results")
    a = ap.parse_args()
    jobs = [(f, arm, s) for f in FAMS for arm in ARMS for ss in SETS.values() for s in ss]
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        rows = pool.map(_job, jobs, chunksize=2)
    res = {(f, arm, s): r for f, arm, s, r in rows}
    lines = ["# Model step-up after a failed check (bugfix, bugfix_hard)", "",
             f"{len(rows)} episodes, simulated model, {time.time() - t0:.0f}s. Priced cost: weak 1/3, mid 1, strong "
             "5/3 of the sim price. W/L per seed against the start profile alone and against the target profile "
             "alone.", "",
             "| family | arm | seeds | success | 95% CI | W/L vs start | W/L vs target | priced $ | $/solved | escalated | steps |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    out = {}
    for f in FAMS:
        for arm, (start, up) in ARMS.items():
            for sname, ss in SETS.items():
                rs = [res[(f, arm, s)] for s in ss]
                n, k = len(rs), sum(r["success"] for r in rs)

                def wl(ref):
                    w = sum(1 for s in ss if res[(f, arm, s)]["success"] and not res[(f, ref, s)]["success"])
                    l = sum(1 for s in ss if res[(f, ref, s)]["success"] and not res[(f, arm, s)]["success"])
                    return w, l
                ws_, wt = (wl(start), wl(up)) if up else (None, None)
                avg = lambda key: sum(r[key] for r in rs) / n
                lo, hi = wilson(k, n)
                row = {"success": k / n, "priced": avg("priced"), "per_solved": avg("priced") * n / k if k else None,
                       "escalated": avg("escalated"), "steps": avg("steps"),
                       "vs_start": ws_, "vs_target": wt}
                out[f"{f}|{arm}|{sname}"] = row
                fmt = lambda x: f"{x[0]}/{x[1]} (p {sign_test(*x):.3f})" if x else "–"
                ps = f"{row['per_solved']:.3f}" if k else "n/a"
                lines.append(f"| {f} | {arm} | {sname} | {k}/{n} | {lo:.0%}–{hi:.0%} | {fmt(ws_)} | {fmt(wt)} | "
                             f"{row['priced']:.3f} | {ps} | {row['escalated']:.0%} | {row['steps']:.1f} |")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "planning-escalate.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / "planning-escalate.json").write_text(json.dumps(out, indent=1))
    print(f"{len(rows)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-escalate.md")


if __name__ == "__main__":
    main()
