"""Retry with a note from the failed attempt vs a fresh retry (round 31, SAGE).

SAGE (Salesforce, arXiv 2511.05931): a fresh second attempt that starts from a short plan
abstracted from the first gained +0.4 to +4.8 points. Here: heavy_run in retry mode (attempts one
after another, stop at the first the task's check accepts), with and without
`abstract_attempts` (failed calls, files changed, how each attempt ended) added to each later
attempt's request; the same number of attempts, so the same budget. Families: planmaze (find the
one start-up mode that works, tight step budget) and bugfix_hard; recommended preset, weak/mid/strong,
seeds 0-29 and 100-129. The sim agent avoids a failed option once it sees it failed (with the
family's own anchor rate), the same rule it applies to failures in its own context.

Usage: PYTHONPATH=. python -m harness.planning.bench.sage --out docs/results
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
from evals.suite import FAMILIES, config_by_name
from harness.agent import Agent, SimClock
from harness.planning.bench.run import sign_test, wilson
from harness.planning.heavy import abstract_attempts, heavy_run

FAMS = ("planmaze", "bugfix_hard")
PROFS = ("weak", "mid", "strong")
ARMS = {"single": (1, False), "retry up to 2": (2, False), "retry up to 2, with notes": (2, True),
        "retry up to 3": (3, False), "retry up to 3, with notes": (3, True)}
SEEDS = list(range(0, 30)) + list(range(100, 130))


def episode(fam: str, prof: str, seed: int, arm: str) -> dict:
    n, notes = ARMS[arm]
    task = FAMILIES[fam](seed)
    ws = Path(tempfile.mkdtemp(prefix="sage-"))
    try:
        task.setup(ws)
        cfg = replace(config_by_name("recommended"), max_steps=task.max_steps, context_window=PROFILES[prof].window)

        def run_one(k, ws_k, hint=None):
            sim_seed = seed if k == 0 else seed * 1009 + k
            model = SimModel(task, PROFILES[prof], seed=sim_seed)
            model.workspace = str(ws_k)
            agent = Agent(model, ws_k, cfg, verifier=task.verifier(ws_k), catalog=task.catalog(), skills=task.skills(),
                          task_hooks=task.hooks(ws_k), clock=SimClock(), seed=sim_seed)
            res = agent.run(task.prompt() + (f"\n\n{hint}" if hint else ""))
            u = res.usage
            u.add(agent.sub_usage)
            return res, {"cost": u.cost()}

        best, attempts = heavy_run(ws, n, run_one, lambda w: task.verifier(w)(), stop_on_pass=True,
                                   hint_from=abstract_attempts if notes else None)
        return {"success": bool(best.verified), "cost": sum(a.extra["cost"] for a in attempts),
                "attempts": len(attempts)}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _job(a):
    return a, episode(*a)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/results")
    a = ap.parse_args()
    jobs = [(f, p, s, arm) for f in FAMS for p in PROFS for arm in ARMS for s in SEEDS]
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        res = dict(pool.map(_job, jobs, chunksize=4))
    lines = ["# Retry with a note from the failed attempt vs a fresh retry (planmaze, bugfix_hard)", "",
             f"{len(res)} episodes, simulated model, {time.time() - t0:.0f}s. Attempts run one after another and "
             "stop at the first the task's check accepts. W/L per seed against the fresh retry with the same "
             "number of attempts.", "",
             "| family | profile | arm | success | 95% CI | W/L vs fresh retry | attempts | $/episode | $/solved |",
             "|---|---|---|---|---|---|---|---|---|"]
    out = {}
    for f in FAMS:
        for p in PROFS:
            for arm, (n, notes) in ARMS.items():
                rs = [res[(f, p, s, arm)] for s in SEEDS]
                k = sum(r["success"] for r in rs)
                lo, hi = wilson(k, len(rs))
                wl = "–"
                if notes:
                    ref = f"retry up to {n}"
                    w = sum(1 for s in SEEDS if res[(f, p, s, arm)]["success"] and not res[(f, p, s, ref)]["success"])
                    l = sum(1 for s in SEEDS if res[(f, p, s, ref)]["success"] and not res[(f, p, s, arm)]["success"])
                    wl = f"{w}/{l} (p {sign_test(w, l):.3f})"
                cost = sum(r["cost"] for r in rs) / len(rs)
                att = sum(r["attempts"] for r in rs) / len(rs)
                out[f"{f}|{p}|{arm}"] = {"success": k / len(rs), "cost": cost, "attempts": att}
                ps = f"{cost * len(rs) / k:.4f}" if k else "n/a"
                lines.append(f"| {f} | {p} | {arm} | {k}/{len(rs)} | {lo:.0%}–{hi:.0%} | {wl} | {att:.2f} | {cost:.4f} | {ps} |")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "planning-sage.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / "planning-sage.json").write_text(json.dumps(out, indent=1))
    print(f"{len(res)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-sage.md")


if __name__ == "__main__":
    main()
