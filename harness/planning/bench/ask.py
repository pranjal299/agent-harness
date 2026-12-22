"""ask_user on vague and clear requests (round 27).

Task planask (bench/tasks.py): the total for "the client's region", three regions on disk, the
request either names the region (clear) or doesn't (vague). Arms on the recommended preset:
ask_user off; on, with a simulated user who answers; on, with no one to answer (unattended run).
How often the agent asks, needed or not, and how often the user answers are the task's stated
assumptions (P_ASK, P_SPURIOUS, p_answer), so the vague-task success follows from them; what the
sim measures on its own is the cost of carrying the tool and of a needless question. Seeds 0-29
and 100-129.

Usage: PYTHONPATH=. python -m harness.planning.bench.ask --out docs/results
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
from evals.suite import config_by_name
from harness.agent import Agent, SimClock
from harness.planning.bench.run import sign_test, wilson
from harness.planning.bench.tasks import PlanAskTask

ARMS = ("off", "on, user answers", "on, no one answers")
VARIANTS = ("vague", "clear")
PROFS = ("weak", "mid", "strong")
SETS = {"tuning": range(0, 30), "held-out": range(100, 130)}


def episode(prof: str, variant: str, seed: int, arm: str) -> dict:
    task = PlanAskTask(seed, vague=variant == "vague")
    ws = Path(tempfile.mkdtemp(prefix="ask-"))
    try:
        task.setup(ws)
        cfg = replace(config_by_name("recommended" + ("" if arm == "off" else "+ask_user")),
                      max_steps=task.max_steps, context_window=PROFILES[prof].window)
        model = SimModel(task, PROFILES[prof], seed=seed)
        model.workspace = str(ws)
        agent = Agent(model, ws, cfg, verifier=task.verifier(ws), catalog=task.catalog(), skills=task.skills(),
                      task_hooks=task.hooks(ws), clock=SimClock(), seed=seed)
        if arm == "on, user answers":
            agent.user_answer = task.user_answer
        res = agent.run(task.prompt())
        total = res.usage
        total.add(agent.sub_usage)
        return {"success": bool(task.check(ws, res)), "cost": total.cost(), "steps": res.steps,
                "asked": res.stats.get("ask_user_calls", 0) > 0}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _job(a):
    return a, episode(*a)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/results")
    a = ap.parse_args()
    jobs = [(p, v, s, arm) for p in PROFS for v in VARIANTS for arm in ARMS for ss in SETS.values() for s in ss]
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        rows = pool.map(_job, jobs, chunksize=8)
    res = dict(rows)
    lines = ["# ask_user on vague and clear requests (planask)", "",
             f"{len(rows)} episodes, simulated model and user, {time.time() - t0:.0f}s. Asking rates and the user's "
             "answer rate are assumptions (bench/tasks.py PlanAskTask). W/L per seed against ask_user off.", "",
             "| agent | request | arm | seeds | success | 95% CI | W/L vs off | asked | steps | $/episode | $/solved |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    out = {}
    for p in PROFS:
        for v in VARIANTS:
            for arm in ARMS:
                for sname, ss in SETS.items():
                    rs = [res[(p, v, s, arm)] for s in ss]
                    n, k = len(rs), sum(r["success"] for r in rs)
                    w = sum(1 for s in ss if res[(p, v, s, arm)]["success"] and not res[(p, v, s, "off")]["success"])
                    l = sum(1 for s in ss if res[(p, v, s, "off")]["success"] and not res[(p, v, s, arm)]["success"])
                    avg = lambda key: sum(r[key] for r in rs) / n
                    lo, hi = wilson(k, n)
                    row = {"success": k / n, "vs_off": (w, l), "asked": avg("asked"), "steps": avg("steps"),
                           "cost": avg("cost"), "per_solved": avg("cost") * n / k if k else None}
                    out[f"{p}|{v}|{arm}|{sname}"] = row
                    ps = f"{row['per_solved']:.4f}" if k else "n/a"
                    lines.append(f"| {p} | {v} | {arm} | {sname} | {k}/{n} | {lo:.0%}–{hi:.0%} | {w}/{l} "
                                 f"(p {sign_test(w, l):.3f}) | {row['asked']:.0%} | {row['steps']:.1f} | "
                                 f"{row['cost']:.4f} | {ps} |")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "planning-ask.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / "planning-ask.json").write_text(json.dumps(out, indent=1))
    print(f"{len(rows)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-ask.md")


if __name__ == "__main__":
    main()
