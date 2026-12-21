"""Delegated reading on benchreport (round 9, the lead's planner/writer pick).

The lead runs a one-time measurement, then must read 24 tuning notes before writing a report
that quotes the measurement. Arms on the recommended preset:
- self: the lead reads every note itself (the shared `benchreport` policy);
- values: 4 parallel children (spawn_subagents) read 6 notes each and return the settings;
- files: the same children write config/part_<k>.txt and return only the path; the lead joins
  the parts with one shell command (Anthropic's research system: workers write artifacts and
  hand back references; WebWeaver: the writer only sees what it needs);
- sequential: files, one spawn_subagent per turn;
files and sequential with `subagent_finish_gate` (a child can't finish before writing the file its
task names); and self / files again with the context aids that rescue the baseline switched off
(archive_cleared, notes_memory, episode_eviction), to see whether delegation replaces them.

Reported: success, which part failed, cost (lead + children), $/solved, the lead's own input
tokens, wall time, critical steps, and how often a child failed and the lead fell back.

Usage: PYTHONPATH=. python -m harness.planning.bench.delegate --seeds 30 --out docs/results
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

PROFS = ("weak", "mid", "strong")
BARE = "recommended|-archive_cleared|-notes_memory|-episode_eviction"
# The preset holds both helper checks on since lead round 13, so each arm names what it removes.
NO_CHECKS = "|-subagent_finish_gate|-placeholder_check"
ARMS = {  # name: (config, mode)
    "self": ("recommended" + NO_CHECKS, "self"),
    "values": ("recommended" + NO_CHECKS, "values"),
    "files": ("recommended" + NO_CHECKS, "files"),
    "sequential": ("recommended" + NO_CHECKS, "sequential"),
    "files +child gate": ("recommended|-placeholder_check", "files"),
    "sequential +child gate": ("recommended|-placeholder_check", "sequential"),
    "files +placeholder check": ("recommended|-subagent_finish_gate", "files"),
    "files +child gate +placeholder check": ("recommended", "files"),
    "self, no context aids": (BARE + NO_CHECKS, "self"),
    "files, no context aids": (BARE + NO_CHECKS, "files"),
    "files +child gate, no context aids": (BARE + "|-placeholder_check", "files"),
    "files +child gate +placeholder check, no context aids": (BARE, "files"),
}


def episode(seed: int, profile: str, arm: str) -> dict:
    cfg_name, mode = ARMS[arm]
    task = BENCH_ONLY["planreport"](seed)
    task.mode = mode
    ws = Path(tempfile.mkdtemp(prefix="pd-"))
    try:
        task.setup(ws)
        cfg = replace(config_by_name(cfg_name), max_steps=task.max_steps, context_window=PROFILES[profile].window)
        sim = SimModel(task, PROFILES[profile], seed=seed)
        sim.workspace = str(ws)
        model = CrashingModel(sim, None)
        clock = SimClock()
        agent = Agent(model, ws, cfg, verifier=task.verifier(ws), catalog=task.catalog(), skills=task.skills(),
                      task_hooks=task.hooks(ws), clock=clock, seed=seed)
        res = agent.run(task.prompt())
        lead_in = res.usage.input_tokens + res.usage.cache_read_tokens + res.usage.cache_write_tokens
        usage = res.usage
        usage.add(agent.sub_usage)
        ok = task.check(ws, res)
        parts = BenchReportTask.PARTS.get(task.id, {})
        return {"success": ok, "cost": usage.cost(), "time": clock.now(), "lead_steps": res.steps,
                "critical": res.steps + agent.stats.get("critical_sub_steps", 0), "lead_in": lead_in,
                "fallback": bool(task.state.get("fallback")), "baseline_ok": bool(parts.get("baseline")),
                "tuning_ok": bool(parts.get("tuning"))}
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
    lines = ["# Delegated reading on benchreport", "",
             f"{len(rows)} episodes, seeds {seeds[0]}..{seeds[-1]}, simulated model, {time.time() - t0:.0f}s. W/L is per seed "
             "against `self` on the same preset. Cost counts the lead and its children. Lead input = the lead's own "
             "input tokens (uncached, cache reads and writes). Critical steps = lead steps plus the longest child per "
             "stage. \"No context aids\" turns off archive_cleared, notes_memory and episode_eviction.", "",
             "| arm | profile | success | 95% CI | W/L | p | baseline ok | tuning ok | cost $ | $/solved | lead input | "
             "time s | critical steps | fallback |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    out = {}
    for arm in ARMS:
        ref_arm = "self, no context aids" if "no context aids" in arm else "self"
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
                   "baseline_ok": avg("baseline_ok"), "tuning_ok": avg("tuning_ok"), "lead_in": avg("lead_in"),
                   "time": avg("time"), "critical": avg("critical"), "fallback": avg("fallback")}
            out[f"{arm}|{prof}"] = row
            ps = f"{row['per_solved']:.3f}" if k else "n/a"
            lines.append(f"| {arm} | {prof} | {k}/{n} | {lo:.0%}–{hi:.0%} | {w}/{l} | {sign_test(w, l):.3f} | "
                         f"{row['baseline_ok']:.0%} | {row['tuning_ok']:.0%} | {cost:.3f} | {ps} | {row['lead_in']/1000:.0f}k | "
                         f"{row['time']:.0f} | {row['critical']:.1f} | {row['fallback']:.0%} |")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / f"planning-delegate{a.tag}.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / f"planning-delegate{a.tag}.json").write_text(json.dumps(out, indent=1))
    print(f"{len(rows)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-delegate{a.tag}.md")


if __name__ == "__main__":
    main()
