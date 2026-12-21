"""Grouped to-do list against the flat one on a long plan (round 13).

Task planpages: 24 items, each a long spec to read and a one-line file to write, 62 steps. Arms on
the recommended preset:
- no plan: todo_recitation off (no list to fall back on);
- flat: the preset (the plan restated as [x]/[ ] lines in list order);
- grouped: +todo_grouped (in progress / to do / done headings with counts);
- grouped, no reread gain: the same config with the modelled reread factor set to 1.0, so the
  only difference from flat is the text itself (tokens).

The misread rate per turn is modelled (weak 0.15, mid 0.06, strong 0.02); the grouped factor is
4.73/10.21 from arXiv 2612.16239. Seeds 0-29 (tuning) and 100-129 (held out) are reported apart.

Usage: PYTHONPATH=. python -m harness.planning.bench.grouped --out docs/results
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
from harness.planning.bench.tasks import BENCH_ONLY

PROFS = ("weak", "mid", "strong")
MISREAD = {"weak": 0.15, "mid": 0.06, "strong": 0.02}
WINDOW = int(os.environ.get("PLANPAGES_WINDOW", "0"))  # 0: the profile's own window
ARMS = {  # name: (config, grouped_factor or None for the task default)
    "no plan": ("recommended|-todo_recitation", None),
    "flat": ("recommended", None),
    "grouped": ("recommended|+todo_grouped", None),
    "grouped, no reread gain": ("recommended|+todo_grouped", 1.0),
}
SEED_SETS = {"seeds 0-29": range(0, 30), "seeds 100-129": range(100, 130)}


def episode(seed: int, profile: str, arm: str) -> dict:
    cfg_name, factor = ARMS[arm]
    task = BENCH_ONLY["planpages"](seed)
    task.p_misread = MISREAD[profile]
    if factor is not None:
        task.grouped_factor = factor
    ws = Path(tempfile.mkdtemp(prefix="pg-"))
    try:
        task.setup(ws)
        cfg = replace(config_by_name(cfg_name), max_steps=task.max_steps, context_window=WINDOW or PROFILES[profile].window)
        sim = SimModel(task, PROFILES[profile], seed=seed)
        sim.workspace = str(ws)
        clock = SimClock()
        agent = Agent(CrashingModel(sim, None), ws, cfg, verifier=task.verifier(ws), catalog=task.catalog(),
                      skills=task.skills(), task_hooks=task.hooks(ws), clock=clock, seed=seed)
        res = agent.run(task.prompt())
        u = res.usage
        return {"success": task.check(ws, res), "cost": u.cost(), "steps": res.steps,
                "input": u.input_tokens + u.cache_read_tokens + u.cache_write_tokens,
                "rereads": task.state.get("rereads", 0), "rewrites": task.state.get("rewrites", 0),
                "misreads": task.state.get("misreads", 0),
                "missing": [n for n in task.items if not (ws / "out" / f"item_{n}.txt").exists()],
                "summary": res.summary[:80],
                "compactions": agent.stats.get("compactions", 0), "grouped": agent.stats.get("todo_grouped", 0)}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _job(a):
    arm, prof, seed = a
    return arm, prof, seed, episode(seed, prof, arm)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/results")
    ap.add_argument("--workers", type=int, default=min(16, os.cpu_count() or 4))
    a = ap.parse_args()
    seeds = [s for r in SEED_SETS.values() for s in r]
    jobs = [(arm, p, s) for arm in ARMS for p in PROFS for s in seeds]
    t0 = time.time()
    with Pool(a.workers) as pool:
        rows = pool.map(_job, jobs, chunksize=2)
    res: dict = {}
    for arm, prof, seed, r in rows:
        res.setdefault((arm, prof), {})[seed] = r
    lines = ["# Grouped to-do list on a long plan (planpages)", "",
             f"{len(rows)} episodes, simulated model, {time.time() - t0:.0f}s. W/L is per seed against `flat`. "
             "Misread rates and the grouped factor are modelled (see the module docstring); the "
             "\"no reread gain\" arm sets the factor to 1.0, so its difference from flat is the text alone. "
             "Rereads = spec reads for an item already written; input = input tokens incl. cache reads/writes.", "",
             "| seeds | arm | profile | success | 95% CI | W/L | p | cost $ | $/solved | steps | input | rereads | rewrites |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    out = {}
    for label, rng in SEED_SETS.items():
        for arm in ARMS:
            for prof in PROFS:
                rs = {s: res[(arm, prof)][s] for s in rng}
                ref = {s: res[("flat", prof)][s] for s in rng}
                n = len(rs)
                k = sum(r["success"] for r in rs.values())
                lo, hi = wilson(k, n)
                w = sum(1 for s in rs if rs[s]["success"] and not ref[s]["success"])
                l = sum(1 for s in rs if ref[s]["success"] and not rs[s]["success"])
                avg = lambda f: sum(r[f] for r in rs.values()) / n
                cost = avg("cost")
                row = {"success": k / n, "wins": w, "losses": l, "cost": cost,
                       "per_solved": cost * n / k if k else None, "steps": avg("steps"), "input": avg("input"),
                       "rereads": avg("rereads"), "rewrites": avg("rewrites"), "compactions": avg("compactions")}
                out[f"{label}|{arm}|{prof}"] = row
                ps = f"{row['per_solved']:.3f}" if k else "n/a"
                lines.append(f"| {label} | {arm} | {prof} | {k}/{n} | {lo:.0%}–{hi:.0%} | {w}/{l} | "
                             f"{sign_test(w, l):.3f} | {cost:.3f} | {ps} | {row['steps']:.1f} | "
                             f"{row['input']/1000:.0f}k | {row['rereads']:.2f} | {row['rewrites']:.2f} |")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "planning-grouped.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / "planning-grouped.json").write_text(json.dumps(out, indent=1))
    print(f"{len(rows)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-grouped.md")


if __name__ == "__main__":
    main()
