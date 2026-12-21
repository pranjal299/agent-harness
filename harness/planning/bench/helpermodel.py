"""Helpers on a cheaper model than the lead (round 18).

Idea (ideas log, Dec 21; arXiv 2612.02273): hand read-only work to a cheap model pool with a
short spec and take back only the result; on 400 paired SWE-bench Pro runs median cost fell 13%
with no significant accuracy change. Here the lead delegates the 24 tuning notes of planreport
(`files` mode: 4 helpers write config/part_<k>.txt) on the recommended preset, which holds both
helper checks (subagent_finish_gate, placeholder_check). The helpers run on the lead's profile or
on a weaker one. The sim has one price, so cost is shown twice: at that price for everyone, and
with helper tokens at HELPER_PRICE of it (a small model at about a third of a mid one's price).
`self` (the lead reads every note, no helpers) is the reference for cost. Seeds 0-29 and 100-129.

Usage: PYTHONPATH=. python -m harness.planning.bench.helpermodel --out docs/results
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

HELPER_PRICE = 1 / 3
ARMS = {  # name: (lead profile, helper profile or None for the lead's model, mode)
    "mid, reads itself": ("mid", None, "self"),
    "mid, mid helpers": ("mid", None, "files"),
    "mid, weak helpers": ("mid", "weak", "files"),
    "strong, reads itself": ("strong", None, "self"),
    "strong, strong helpers": ("strong", None, "files"),
    "strong, mid helpers": ("strong", "mid", "files"),
    "strong, weak helpers": ("strong", "weak", "files"),
}
PAIRS = {"mid, weak helpers": "mid, mid helpers", "strong, mid helpers": "strong, strong helpers",
         "strong, weak helpers": "strong, strong helpers"}
SETS = {"tuning": range(0, 30), "held-out": range(100, 130)}


def episode(seed: int, arm: str) -> dict:
    lead, helper, mode = ARMS[arm]
    task = BENCH_ONLY["planreport"](seed)
    task.mode = mode
    ws = Path(tempfile.mkdtemp(prefix="hm-"))
    try:
        task.setup(ws)
        cfg = replace(config_by_name("recommended"), max_steps=task.max_steps, context_window=PROFILES[lead].window)
        sim = SimModel(task, PROFILES[lead], seed=seed)
        sim.workspace = str(ws)
        agent = Agent(CrashingModel(sim, None), ws, cfg, verifier=task.verifier(ws), catalog=task.catalog(),
                      skills=task.skills(), task_hooks=task.hooks(ws), clock=SimClock(), seed=seed)
        if helper:
            hs = SimModel(task, PROFILES[helper], seed=seed * 7 + 1)
            hs.workspace = str(ws)
            agent.child_model = CrashingModel(hs, None)
        res = agent.run(task.prompt())
        total = res.usage
        total.add(agent.sub_usage)
        full = total.cost()
        helper_cost = agent.sub_usage.cost()
        priced = full - helper_cost * (1 - HELPER_PRICE) if helper else full
        if not helper and mode != "self":  # same-model helpers: price them like the lead
            priced = full
        return {"success": task.check(ws, res), "cost": full, "priced": priced, "helper_cost": helper_cost,
                "fallback": bool(task.state.get("fallback"))}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _job(a):
    arm, seed = a
    return arm, seed, episode(seed, arm)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/results")
    a = ap.parse_args()
    jobs = [(arm, s) for arm in ARMS for ss in SETS.values() for s in ss]
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        rows = pool.map(_job, jobs, chunksize=2)
    res = {(arm, s): r for arm, s, r in rows}
    lines = ["# Helpers on a cheaper model (planreport, files mode, recommended preset)", "",
             f"{len(rows)} episodes, simulated model, {time.time() - t0:.0f}s. W/L per seed against the same lead "
             f"with helpers on its own model. \"Priced\" counts helper tokens at {HELPER_PRICE:.2f} of the one sim "
             "price when the helpers run on a weaker profile; same-model helpers and the lead pay full price.", "",
             "| arm | seeds | success | 95% CI | W/L | p | cost $ (one price) | cost $ priced | $/solved priced | helper share | fallback |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    out = {}
    for arm in ARMS:
        for sname, ss in SETS.items():
            rs = [res[(arm, s)] for s in ss]
            n, k = len(rs), sum(r["success"] for r in rs)
            ref = PAIRS.get(arm)
            w = l = 0
            if ref:
                w = sum(1 for s in ss if res[(arm, s)]["success"] and not res[(ref, s)]["success"])
                l = sum(1 for s in ss if res[(ref, s)]["success"] and not res[(arm, s)]["success"])
            avg = lambda f: sum(r[f] for r in rs) / n
            lo, hi = wilson(k, n)
            share = avg("helper_cost") / avg("cost") if avg("cost") else 0
            row = {"success": k / n, "wins": w, "losses": l, "cost": avg("cost"), "priced": avg("priced"),
                   "per_solved": avg("priced") * n / k if k else None, "helper_share": share, "fallback": avg("fallback")}
            out[f"{arm}|{sname}"] = row
            ps = f"{row['per_solved']:.3f}" if k else "n/a"
            wl = f"{w}/{l} | {sign_test(w, l):.3f}" if ref else "– | –"
            lines.append(f"| {arm} | {sname} | {k}/{n} | {lo:.0%}–{hi:.0%} | {wl} | {row['cost']:.3f} | "
                         f"{row['priced']:.3f} | {ps} | {share:.0%} | {row['fallback']:.0%} |")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "planning-helpermodel.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / "planning-helpermodel.json").write_text(json.dumps(out, indent=1))
    print(f"{len(rows)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-helpermodel.md")


if __name__ == "__main__":
    main()
