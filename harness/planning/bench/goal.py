"""Continuing across sessions on benchreport: the budget-stop progress note (round 10, goal mode).

The task (`plangoal`) needs about 28 steps; each session gets 20, so the first session stops
unfinished and a fresh session on the same workspace continues, up to 3 sessions. The first
benchmark run is a one-time measurement, so a session that doesn't know it ran loses the baseline.

Arms, each on the recommended preset and again with the context aids off (archive_cleared,
notes_memory and episode_eviction; notes_memory is what carries facts between sessions today):
- no note: what the harness does now;
- note: budget_stop_note, both parts (the model's own note plus the harness's record);
- harness part only: no side call, only the record of files, commands and saved outputs;
- model part only: only the model's note;
- one long session: 60 steps in one session, the reference for what the split costs.

Reported per profile: success after the last session, sessions used, baseline right, tuning right,
how often the benchmark ran more than twice, cost, $/solved, total steps, W/L against "no note".

Usage: PYTHONPATH=. python -m harness.planning.bench.goal --seeds 30 --out docs/results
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
from evals.tasks.benchreport import BenchReportTask
from harness.agent import Agent, SimClock
from harness.planning.bench.run import sign_test, wilson
from harness.planning.bench.tasks import BENCH_ONLY
from harness.types import Usage

PROFS = ("weak", "mid", "strong")
BARE = "recommended|-archive_cleared|-notes_memory|-episode_eviction"
NOTE = "|+budget_stop_note"  # kept explicit so the arms read the same whatever the preset holds
ARMS = {  # name: (config, extra, single long session)
    "no note": ("recommended|-budget_stop_note", {}, False),  # the preset has the note on since lead round 12
    "note": ("recommended" + NOTE, {}, False),
    "harness part only": ("recommended" + NOTE, {"budget_stop_note.mode": "harness"}, False),
    "model part only": ("recommended" + NOTE, {"budget_stop_note.mode": "model"}, False),
    "one long session": ("recommended|-budget_stop_note", {}, True),
    "no note, no context aids": (BARE + "|-budget_stop_note", {}, False),
    "note, no context aids": (BARE + NOTE, {}, False),
    "harness part only, no context aids": (BARE + NOTE, {"budget_stop_note.mode": "harness"}, False),
    "model part only, no context aids": (BARE + NOTE, {"budget_stop_note.mode": "model"}, False),
}


def episode(seed: int, profile: str, arm: str) -> dict:
    cfg_name, extra, single = ARMS[arm]
    task = BENCH_ONLY["plangoal"](seed)
    ws = Path(tempfile.mkdtemp(prefix="pg-"))
    try:
        task.setup(ws)
        base = config_by_name(cfg_name)
        steps_per = 3 * task.session_steps if single else task.session_steps
        cfg = replace(base, max_steps=steps_per, context_window=PROFILES[profile].window,
                      extra={**base.extra, **extra})
        sim = SimModel(task, PROFILES[profile], seed=seed)
        sim.workspace = str(ws)
        model = CrashingModel(sim, None)
        clock = SimClock()
        usage, steps, sessions, notes = Usage(), 0, 0, 0
        res = None
        for k in range(1 if single else task.max_sessions):
            sessions += 1
            task.state.clear()  # the model's private memory does not outlive the session
            agent = Agent(model, ws, cfg, verifier=task.verifier(ws), catalog=task.catalog(), skills=task.skills(),
                          task_hooks=task.hooks(ws), clock=clock, seed=seed * 31 + k)
            res = agent.run(task.prompt())
            usage.add(res.usage)
            steps += res.steps
            notes += int(res.stats.get("progress_notes", 0))
            if res.finished:
                break
        ok = task.check(ws, res)
        parts = BenchReportTask.PARTS.get(task.id, {})
        runs_file = ws / ".bench_runs"
        bench_runs = int(runs_file.read_text()) if runs_file.exists() else 0
        return {"success": ok, "cost": usage.cost(), "steps": steps, "sessions": sessions, "notes": notes,
                "time": clock.now(), "baseline_ok": bool(parts.get("baseline")), "tuning_ok": bool(parts.get("tuning")),
                "extra_runs": bench_runs > 2}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _job(a):
    arm, prof, seed = a
    return arm, prof, seed, episode(seed, prof, arm)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--seed-start", type=int, default=0, help="first seed (held-out runs use 100)")
    ap.add_argument("--tag", default="", help="suffix for the result file names")
    ap.add_argument("--out", default="docs/results")
    a = ap.parse_args()
    seeds = range(a.seed_start, a.seed_start + a.seeds)
    jobs = [(arm, p, s) for arm in ARMS for p in PROFS for s in seeds]
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        rows = pool.map(_job, jobs, chunksize=2)
    res: dict = {}
    for arm, prof, seed, r in rows:
        res.setdefault((arm, prof), {})[seed] = r
    lines = ["# Continuing across sessions: the budget-stop progress note", "",
             f"{len(rows)} episodes, seeds {seeds[0]}..{seeds[-1]}, simulated model, {time.time() - t0:.0f}s. Task `plangoal` "
             "(benchreport needing ~28 steps) with 20 steps per session and up to 3 sessions on one workspace. W/L is "
             "per seed against `no note` on the same preset. \"No context aids\" turns off archive_cleared, notes_memory "
             "and episode_eviction. Extra bench runs = the one-time benchmark ran more than twice (a session re-ran it).",
             "",
             "| arm | profile | success | 95% CI | W/L | p | sessions | baseline ok | tuning ok | extra bench runs | "
             "cost $ | $/solved | steps |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    out = {}
    for arm in ARMS:
        ref_arm = "no note, no context aids" if "no context aids" in arm else "no note"
        for prof in PROFS:
            rs, ref = res[(arm, prof)], res[(ref_arm, prof)]
            n = len(rs)
            k = sum(r["success"] for r in rs.values())
            lo, hi = wilson(k, n)
            w = sum(1 for s in rs if rs[s]["success"] and not ref[s]["success"])
            l = sum(1 for s in rs if ref[s]["success"] and not rs[s]["success"])
            avg = lambda f: sum(r[f] for r in rs.values()) / n
            cost = avg("cost")
            row = {"success": k / n, "cost": cost, "per_solved": cost * n / k if k else None, "wins": w, "losses": l,
                   "sessions": avg("sessions"), "baseline_ok": avg("baseline_ok"), "tuning_ok": avg("tuning_ok"),
                   "extra_runs": avg("extra_runs"), "steps": avg("steps"), "notes": avg("notes")}
            out[f"{arm}|{prof}"] = row
            ps = f"{row['per_solved']:.3f}" if k else "n/a"
            lines.append(f"| {arm} | {prof} | {k}/{n} | {lo:.0%}–{hi:.0%} | {w}/{l} | {sign_test(w, l):.3f} | "
                         f"{row['sessions']:.2f} | {row['baseline_ok']:.0%} | {row['tuning_ok']:.0%} | "
                         f"{row['extra_runs']:.0%} | {cost:.3f} | {ps} | {row['steps']:.1f} |")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / f"planning-goal{a.tag}.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / f"planning-goal{a.tag}.json").write_text(json.dumps(out, indent=1))
    print(f"{len(rows)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-goal{a.tag}.md")


if __name__ == "__main__":
    main()
