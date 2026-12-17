"""Planner pass (`planner_pass`): a separate planning call writes the to-do list first.

Families: planbrief (deliverables scattered through a long brief) and planlist (the same
deliverables as a list at the top, the control). Arms on the recommended preset:
- recommended: the main model writes its own to-do list from what it sees on turn one;
- +planner_pass: one extra call by the same model, with only the request in context;
- +planner_pass, strong planner: the planning call goes to the strong profile (a "reasoning
  sandwich"). The cost model prices every call the same, so this arm's cost leaves out the
  stronger model's higher price; planner tokens are reported separately for that reason;
- +request_checklist and +critic_review: the two finish-time checks, for comparison;
- -todo_recitation: no to-do list at all;
- -completion_checklist, with and without the planner: where the first plan's quality is all there is.

Usage: PYTHONPATH=. python -m harness.planning.bench.planner --seeds 30 --out docs/results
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
from evals.suite import config_by_name
from harness.agent import Agent, SimClock
from harness.planning.bench.run import sign_test, wilson
from harness.planning.bench.tasks import BENCH_ONLY, FAMILIES

TASKS = {"planbrief": BENCH_ONLY["planbrief"], "planlist": FAMILIES["planlist"]}
PROFS = ("weak", "mid", "strong")
ARMS = {  # name: (config, planner profile or None)
    "recommended": ("recommended", None),
    "+planner_pass": ("recommended|+planner_pass", None),
    "+planner_pass, strong planner": ("recommended|+planner_pass", "strong"),
    "+request_checklist": ("recommended|+request_checklist", None),
    "+critic_review": ("recommended|+critic_review", None),
    "-todo_recitation": ("recommended|-todo_recitation", None),
    "-completion_checklist": ("recommended|-completion_checklist", None),
    "-completion_checklist +planner_pass": ("recommended|-completion_checklist|+planner_pass", None),
    "-completion_checklist +planner_pass, strong planner": ("recommended|-completion_checklist|+planner_pass", "strong"),
}


def episode(fam: str, seed: int, profile: str, arm: str, brief_lines: int = 300) -> dict:
    cfg_name, planner_prof = ARMS[arm]
    task = TASKS[fam](seed)
    task.brief_lines = brief_lines
    ws = Path(tempfile.mkdtemp(prefix="pl-"))
    try:
        task.setup(ws)
        cfg = replace(config_by_name(cfg_name), max_steps=task.max_steps, context_window=PROFILES[profile].window)
        sim = SimModel(task, PROFILES[profile], seed=seed)
        sim.workspace = str(ws)
        model = CrashingModel(sim, None)
        clock = SimClock()
        agent = Agent(model, ws, cfg, verifier=task.verifier(ws), catalog=task.catalog(), skills=task.skills(),
                      task_hooks=task.hooks(ws), clock=clock, seed=seed)
        if planner_prof:
            agent.planner_model = SimModel(task, PROFILES[planner_prof], seed=seed * 7 + 3)
        before = agent.sub_usage.input_tokens
        res = agent.run(task.prompt())
        usage = res.usage
        usage.add(agent.sub_usage)
        n_plan = agent.stats.get("planner_items", 0)
        return {"success": task.check(ws, res), "cost": usage.cost(), "steps": model.act_calls, "time": clock.now(),
                "planner_items": n_plan, "plan_complete": n_plan >= len(task.items),
                "planner_tokens": agent.sub_usage.input_tokens - before if agent.stats.get("planner_calls") else 0}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _job(a):
    fam, arm, prof, seed, bl = a
    return fam, arm, prof, seed, episode(fam, seed, prof, arm, bl)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--out", default="docs/results")
    ap.add_argument("--brief-lines", type=int, default=300)
    a = ap.parse_args()
    jobs = [(f, arm, p, s, a.brief_lines) for f in TASKS for arm in ARMS for p in PROFS for s in range(a.seeds)]
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        rows = pool.map(_job, jobs, chunksize=2)
    res: dict = {}
    for fam, arm, prof, seed, r in rows:
        res.setdefault((fam, arm, prof), {})[seed] = r
    lines = ["# Planner pass: a separate planning call writes the to-do list", "",
             f"{len(rows)} episodes, seeds 0..{a.seeds - 1}, planbrief brief of {a.brief_lines} lines, simulated model, {time.time() - t0:.0f}s. "
             "W/L is per seed against `recommended`. Full plan = the planning call listed all ten deliverables. "
             "Planner tokens are the planning call's input; the strong-planner arm prices them like the "
             "executor's (see the module docstring).", ""]
    out = {}
    for fam in TASKS:
        lines += [f"## {fam}", "",
                  "| arm | profile | success | 95% CI | W/L | p | cost $ | $/solved | steps | full plan | planner tok |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for arm in ARMS:
            for prof in PROFS:
                rs, ref = res[(fam, arm, prof)], res[(fam, "recommended", prof)]
                n = len(rs)
                k = sum(r["success"] for r in rs.values())
                lo, hi = wilson(k, n)
                w = sum(1 for s in rs if rs[s]["success"] and not ref[s]["success"])
                l = sum(1 for s in rs if ref[s]["success"] and not rs[s]["success"])
                cost = sum(r["cost"] for r in rs.values())
                planned = sum(1 for r in rs.values() if r["planner_items"])
                full = sum(r["plan_complete"] for r in rs.values())
                row = {"success": k / n, "cost": cost / n, "per_solved": cost / k if k else None, "wins": w,
                       "losses": l, "steps": sum(r["steps"] for r in rs.values()) / n,
                       "plan_complete": full / n, "planner_tokens": sum(r["planner_tokens"] for r in rs.values()) / n}
                out[f"{fam}|{arm}|{prof}"] = row
                ps = f"{row['per_solved']:.3f}" if k else "n/a"
                fp = f"{full}/{n}" if planned else "–"
                lines.append(f"| {arm} | {prof} | {k}/{n} | {lo:.0%}–{hi:.0%} | {w}/{l} | {sign_test(w, l):.3f} | "
                             f"{row['cost']:.3f} | {ps} | {row['steps']:.1f} | {fp} | {row['planner_tokens']:.0f} |")
        lines.append("")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    stem = f"planning-planner-{a.brief_lines}"
    (Path(a.out) / f"{stem}.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / f"{stem}.json").write_text(json.dumps(out, indent=1))
    print(f"{len(rows)} episodes in {time.time() - t0:.0f}s -> {a.out}/{stem}.md")


if __name__ == "__main__":
    main()
