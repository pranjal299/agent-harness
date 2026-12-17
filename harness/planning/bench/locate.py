"""Bounded parallel retrieval (`parallel_locate`) on bugfix_hard: cost, steps and wall-clock.

Three model behaviours on the same task instances, each with the recommended preset:
- sequential: the shared bugfix oracle, one grep or read per turn (what the suite assumes);
- parallel calls: the model batches its greps, then its windowed reads, into one turn each
  (parallel_tools is on in the preset, so this needs no new tool);
- locate: the model sends every failing function to one `locate` call and edits from the spans.

The arms differ in model behaviour as well as tools, which is an assumption of the simulation:
this measures what the tool saves when a model uses it, not whether a model would.

Usage: PYTHONPATH=. python -m harness.planning.bench.locate --seeds 30 --out docs/results
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import tempfile
import time
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

from evals.runner import CrashingModel
from evals.simmodel import PROFILES, Act, SimModel, View
from evals.tasks.base import call_results
from evals.tasks.bugfix import BugfixHardTask
from harness.agent import Agent, SimClock
from harness.config import recommended
from harness.planning.bench.run import sign_test, wilson

PROFS = ("weak", "mid", "strong")


class RetrievalBugfixHard(BugfixHardTask):
    mode = "sequential"

    def _failing(self, view: View) -> list:
        runs = [(a, r) for a, r in call_results(view, "bash") if "unittest" in a.get("command", "")]
        if not runs or not runs[-1][1]:
            return []
        out = runs[-1][1]
        edits = call_results(view, "edit_file")
        return [b for b in self.bugs if re.search(rf"test_{b.fn}\b", out) and self._current_line(b, edits) != b.fixed]

    def policy(self, view: View) -> list:
        base = super().policy(view)
        if self.mode == "sequential" or not base or not isinstance(base[0], Act):
            return base
        if base[0].tool not in ("grep", "read_file"):
            return base
        edits = call_results(view, "edit_file")
        unseen = [b for b in self._failing(view) if not view.sees(self._current_line(b, edits).strip())]
        if not unseen:
            return base
        if self.mode == "locate" and view.has_tool("locate"):
            asked = {q for a, _ in call_results(view, "locate") for q in a.get("queries", [])}
            qs = [f"def {b.fn}\\b" for b in unseen if f"def {b.fn}\\b" not in asked]
            if qs:
                return [Act("locate", {"queries": qs[:8]})]
            return base
        # parallel calls: all greps in one turn, then all windowed reads in one turn
        greps = [Act("grep", {"pattern": f"def {b.fn}\\b", "path": "pkg"}) for b in unseen
                 if not (view.sees(f"{b.path}:{b.line_no}:") or view.sees(f"def {b.fn}(x):"))]
        if greps:
            return greps
        return [Act("read_file", {"path": b.path, "offset": max(1, b.line_no - 10), "limit": 40}) for b in unseen]


ARMS = {
    "sequential": ("sequential", ()),
    "parallel calls": ("parallel", ()),
    "locate": ("locate", ("parallel_locate",)),
    "locate tool, unused": ("sequential", ("parallel_locate",)),
}


def episode(seed: int, profile: str, arm: str) -> dict:
    mode, flags = ARMS[arm]
    task = RetrievalBugfixHard(seed)
    task.mode = mode
    ws = Path(tempfile.mkdtemp(prefix="loc-"))
    try:
        task.setup(ws)
        cfg = replace(recommended().with_(*flags) if flags else recommended(),
                      max_steps=task.max_steps, context_window=PROFILES[profile].window)
        sim = SimModel(task, PROFILES[profile], seed=seed)
        sim.workspace = str(ws)
        model = CrashingModel(sim, None)
        clock = SimClock()
        agent = Agent(model, ws, cfg, verifier=task.verifier(ws), catalog=task.catalog(), skills=task.skills(),
                      task_hooks=task.hooks(ws), clock=clock, seed=seed)
        res = agent.run(task.prompt())
        usage = res.usage
        usage.add(agent.sub_usage)
        return {"success": task.check(ws, res), "cost": usage.cost(), "time": clock.now(), "steps": model.act_calls,
                "input_tokens": usage.input_tokens + usage.cache_read_tokens + usage.cache_write_tokens, "locate_calls": agent.stats.get("locate_calls", 0)}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _job(a):
    arm, prof, seed = a
    return arm, prof, seed, episode(seed, prof, arm)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--out", default="docs/results")
    a = ap.parse_args()
    jobs = [(arm, p, s) for arm in ARMS for p in PROFS for s in range(a.seeds)]
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        rows = pool.map(_job, jobs, chunksize=2)
    res: dict = {}
    for arm, prof, seed, r in rows:
        res.setdefault((arm, prof), {})[seed] = r
    lines = ["# Bounded parallel retrieval (`parallel_locate`) on bugfix_hard", "",
             f"{len(rows)} episodes, seeds 0..{a.seeds - 1}, preset `recommended`, simulated model, "
             f"{time.time() - t0:.0f}s. Time is the simulated wall clock (model latency plus tool latency). "
             "W/L is per seed against `sequential`. The arms change model behaviour as well as tools (see the "
             "module docstring).", "",
             "| arm | profile | success | 95% CI | W/L | p | cost $ | $/solved | steps | input tok | time s | locate calls |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    out = {}
    for arm in ARMS:
        for prof in PROFS:
            rs, ref = res[(arm, prof)], res[("sequential", prof)]
            n = len(rs)
            k = sum(r["success"] for r in rs.values())
            lo, hi = wilson(k, n)
            w = sum(1 for s in rs if rs[s]["success"] and not ref[s]["success"])
            l = sum(1 for s in rs if ref[s]["success"] and not rs[s]["success"])
            cost = sum(r["cost"] for r in rs.values())
            row = {"success": k / n, "cost": cost / n, "per_solved": cost / k if k else None, "wins": w, "losses": l,
                   **{m: sum(r[m] for r in rs.values()) / n for m in ("steps", "input_tokens", "time", "locate_calls")}}
            out[f"{arm}|{prof}"] = row
            ps = f"{row['per_solved']:.3f}" if k else "n/a"
            lines.append(f"| {arm} | {prof} | {k}/{n} | {lo:.0%}–{hi:.0%} | {w}/{l} | {sign_test(w, l):.3f} | "
                         f"{row['cost']:.3f} | {ps} | {row['steps']:.1f} | {row['input_tokens']:.0f} | "
                         f"{row['time']:.0f} | {row['locate_calls']:.1f} |")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "planning-locate.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / "planning-locate.json").write_text(json.dumps(out, indent=1))
    print(f"{len(rows)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-locate.md")


if __name__ == "__main__":
    main()
