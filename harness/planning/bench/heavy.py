"""Heavy mode as a cost-per-solved study (lead's round 7 pick for ws/planning).

N independent attempts on copies of the workspace, pruned by the repository's own tests (the task
verifier, which the single-run harness already uses as its finish gate), one kept. Controls: one
attempt with N times the step budget (same rough compute), and N attempts picked without the
tests (first that finished), to separate "more tries" from "tests prune the tries".

Run: PYTHONPATH=. python3 -m harness.planning.bench.heavy --seeds 30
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

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

import harness.planning  # noqa: F401
from evals.runner import CrashingModel
from evals.simmodel import PROFILES, SimModel
from evals.tasks.bugfix import BugfixHardTask, BugfixTask
from harness.agent import Agent, SimClock
from harness.config import HarnessConfig, recommended
from harness.planning.bench.run import sign_test, wilson
from harness.planning.heavy import heavy_run

TASKS = {"bugfix_hard": BugfixHardTask, "bugfix": BugfixTask}
PROFS = ("weak", "mid", "strong")
PRESETS = {"recommended": recommended, "minimal": HarnessConfig.minimal}
PRESET = "recommended"
ARMS = {  # name: (attempts, step multiplier, prune with tests[, "retry": stop at first pass, sequential])
    "single": (1, 1, True),
    "single, 2x steps": (1, 2, True),
    "single, 3x steps": (1, 3, True),
    "heavy n=2": (2, 1, True),
    "heavy n=3": (3, 1, True),
    "heavy n=5": (5, 1, True),
    "heavy n=3, no test pick": (3, 1, False),
    "retry up to 3": (3, 1, True, "retry"),
}


def episode(task_cls, seed: int, profile: str, n: int, mult: int, prune: bool, mode: str = "parallel",
            preset: str = "recommended") -> dict:
    task = task_cls(seed)
    ws = Path(tempfile.mkdtemp(prefix=f"hv-{task.family}-"))
    try:
        task.setup(ws)
        base = replace(PRESETS[preset](), max_steps=task.max_steps * mult, context_window=PROFILES[profile].window)

        def run_one(k: int, ws_k: Path):
            sim_seed = seed if k == 0 else seed * 1009 + k
            sim = SimModel(task, PROFILES[profile], seed=sim_seed)
            sim.workspace = str(ws_k)
            model = CrashingModel(sim, None)
            clock = SimClock()
            agent = Agent(model, ws_k, base, verifier=task.verifier(ws_k), catalog=task.catalog(),
                          skills=task.skills(), task_hooks=task.hooks(ws_k), clock=clock, seed=sim_seed)
            res = agent.run(task.prompt())
            usage = res.usage
            usage.add(agent.sub_usage)
            return res, {"cost": usage.cost(), "time": clock.now(), "steps": model.act_calls}

        verify = (lambda w: task.verifier(w)()) if prune else None
        best, attempts = heavy_run(ws, n, run_one, verify, stop_on_pass=(mode == "retry"))
        ok = task.check(ws, best.result)
        return {"success": ok, "cost": sum(a.extra["cost"] for a in attempts),
                "time": (sum if mode == "retry" else max)(a.extra["time"] for a in attempts),
                "attempts": len(attempts), "steps": sum(a.extra["steps"] for a in attempts),
                "attempts_ok": sum(1 for a in attempts if a.verified)}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _job(a):
    fam, arm, prof, seed, preset = a
    spec = ARMS[arm]
    return fam, arm, prof, seed, episode(TASKS[fam], seed, prof, *spec[:3],
                                         mode=spec[3] if len(spec) > 3 else "parallel", preset=preset)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--out", default="docs/results")
    ap.add_argument("--families", default="bugfix_hard")
    ap.add_argument("--preset", default="recommended", choices=sorted(PRESETS))
    a = ap.parse_args()
    fams = a.families.split(",")
    jobs = [(f, arm, p, s, a.preset) for f in fams for arm in ARMS for p in PROFS for s in range(a.seeds)]
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        rows = pool.map(_job, jobs, chunksize=2)
    res = {}
    for fam, arm, prof, seed, r in rows:
        res.setdefault((fam, arm, prof), {})[seed] = r
    lines = ["# Heavy mode: N attempts, pruned by the repository's tests, one kept", "",
             f"{len(rows)} episodes, seeds 0..{a.seeds - 1}, preset `{a.preset}`, simulated model, {time.time() - t0:.0f}s. "
             "Cost and steps are the sum over attempts; time is the slowest attempt (attempts run concurrently), "
             "except for retry, which runs attempts one after another and stops at the first that passes the tests. "
             "$/solved is total cost over solved episodes. W/L is per seed against `single`.", ""]
    out = {}
    for fam in fams:
        lines += [f"## {fam}", "", "| arm | profile | success | 95% CI | W/L | p | cost $ | $/solved | steps | time s |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for arm in ARMS:
            for prof in PROFS:
                rs, ref = res[(fam, arm, prof)], res[(fam, "single", prof)]
                k = sum(r["success"] for r in rs.values())
                lo, hi = wilson(k, len(rs))
                w = sum(1 for s in rs if rs[s]["success"] and not ref[s]["success"])
                l = sum(1 for s in rs if ref[s]["success"] and not rs[s]["success"])
                cost = sum(r["cost"] for r in rs.values())
                row = {"success": k / len(rs), "cost": cost / len(rs), "per_solved": cost / k if k else None,
                       "steps": sum(r["steps"] for r in rs.values()) / len(rs),
                       "time": sum(r["time"] for r in rs.values()) / len(rs), "wins": w, "losses": l}
                out[f"{fam}|{arm}|{prof}"] = row
                ps = f"{row['per_solved']:.3f}" if k else "n/a"
                lines.append(f"| {arm} | {prof} | {k}/{len(rs)} | {lo:.0%}–{hi:.0%} | {w}/{l} | {sign_test(w, l):.3f} | "
                             f"{row['cost']:.3f} | {ps} | {row['steps']:.1f} | {row['time']:.0f} |")
        lines.append("")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    stem = "planning-heavy" + ("" if a.preset == "recommended" else f"-{a.preset}")
    (Path(a.out) / f"{stem}.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / f"{stem}.json").write_text(json.dumps(out, indent=1))
    print(f"{len(rows)} episodes in {time.time() - t0:.0f}s -> {a.out}/{stem}.md")


if __name__ == "__main__":
    main()
