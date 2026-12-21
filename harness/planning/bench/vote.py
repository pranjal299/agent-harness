"""Several reviewers voting before a finish is sent back, on planlist (round 26).

Backlog idea (GitHub Copilot code review, Nov 2026): parallel independent reviewers merged by a
vote threshold, mixed models finding more. The reviewer (`critic_review`) stays off in the preset
because on the sim its false alarms cost about what its catches gain. A majority vote should cut
false alarms; "any of n" should catch more; both cost n reviewer calls.

Setting where the reviewer decides anything: planlist on the recommended preset without the
to-do gate and recitation (so finishes with items missing reach the reviewer), reviewer in free
mode (requirements mode refuses missing files on disk with no model call, which leaves the model
reviewer nothing to decide). The simulated reviewer's detection and false-alarm rates are the
assumptions in bench/tasks.py (CRITIC_DETECT, CRITIC_FALSE_ALARM). Two reviewer-error
correlations: 0 (independent, the best case for a vote) and 0.5 (half the time a reviewer shares
the first one's mistake). The sim has one price; cost is priced per profile as in escalate.py
(weak 1/3, mid 1, strong 5/3), mixed reviewers at their own prices. Seeds 0-29 and 100-129.

Usage: PYTHONPATH=. python -m harness.planning.bench.vote --out docs/results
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

PRICE = {"weak": 1 / 3, "mid": 1.0, "strong": 5 / 3}
BASE = "recommended-todo_gate-todo_recitation"
ARMS = {  # name: (reviewers, revise_at, mixed models, correlation); None = reviewer off
    "off": None,
    "1 reviewer": (1, 1, False, 0.0),
    "3, majority": (3, 2, False, 0.0),
    "3, majority, corr 0.5": (3, 2, False, 0.5),
    "3, any": (3, 1, False, 0.0),
    "3, any, corr 0.5": (3, 1, False, 0.5),
    "3 mixed, majority": (3, 2, True, 0.0),
    "3 mixed, majority, corr 0.5": (3, 2, True, 0.5),
}
PROFS = ("weak", "mid", "strong")
MIXED = ("weak", "mid", "strong")
SETS = {"tuning": range(0, 30), "held-out": range(100, 130)}


def episode(prof: str, seed: int, arm: str) -> dict:
    spec = ARMS[arm]
    task = FAMILIES["planlist"](seed)
    ws = Path(tempfile.mkdtemp(prefix="vote-"))
    try:
        task.setup(ws)
        name = BASE
        if spec:
            n, k, mixed, corr = spec
            name += f"+critic_review|critic_review.mode=free|critic_review.reviewers={n}|critic_review.revise_at={k}"
            task.review_corr = corr
        cfg = replace(config_by_name(name), max_steps=task.max_steps, context_window=PROFILES[prof].window)
        model = SimModel(task, PROFILES[prof], seed=seed)
        model.workspace = str(ws)
        agent = Agent(model, ws, cfg, verifier=task.verifier(ws), catalog=task.catalog(), skills=task.skills(),
                      task_hooks=task.hooks(ws), clock=SimClock(), seed=seed)
        rev_price = PRICE[prof]
        if spec and spec[2]:
            agent.review_models = [SimModel(task, PROFILES[p], seed=seed * 31 + i) for i, p in enumerate(MIXED)]
            rev_price = sum(PRICE[p] for p in MIXED) / len(MIXED)
        res = agent.run(task.prompt())
        main_cost, sub_cost = res.usage.cost(), agent.sub_usage.cost()
        return {"success": bool(task.check(ws, res)), "priced": main_cost * PRICE[prof] + sub_cost * rev_price,
                "calls": res.stats.get("critic_calls", 0), "rejections": res.stats.get("critic_rejections", 0),
                "steps": res.steps}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _job(a):
    prof, arm, seed = a
    return prof, arm, seed, episode(prof, seed, arm)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/results")
    a = ap.parse_args()
    jobs = [(p, arm, s) for p in PROFS for arm in ARMS for ss in SETS.values() for s in ss]
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        rows = pool.map(_job, jobs, chunksize=4)
    res = {(p, arm, s): r for p, arm, s, r in rows}
    lines = ["# Several reviewers voting (planlist, no to-do gate, reviewer in free mode)", "",
             f"{len(rows)} episodes, simulated model and reviewer, {time.time() - t0:.0f}s. Priced cost: weak 1/3, "
             "mid 1, strong 5/3 of the sim price; mixed reviewers are one each of weak, mid and strong. W/L per seed "
             "against one reviewer and against no reviewer.", "",
             "| agent | arm | seeds | success | 95% CI | W/L vs 1 reviewer | W/L vs off | priced $ | $/solved | "
             "reviewer calls | sent back |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    out = {}
    for p in PROFS:
        for arm in ARMS:
            for sname, ss in SETS.items():
                rs = [res[(p, arm, s)] for s in ss]
                n, k = len(rs), sum(r["success"] for r in rs)

                def wl(ref):
                    w = sum(1 for s in ss if res[(p, arm, s)]["success"] and not res[(p, ref, s)]["success"])
                    l = sum(1 for s in ss if res[(p, ref, s)]["success"] and not res[(p, arm, s)]["success"])
                    return w, l
                avg = lambda key: sum(r[key] for r in rs) / n
                lo, hi = wilson(k, n)
                row = {"success": k / n, "priced": avg("priced"), "per_solved": avg("priced") * n / k if k else None,
                       "calls": avg("calls"), "rejections": avg("rejections"),
                       "vs_one": wl("1 reviewer"), "vs_off": wl("off")}
                out[f"{p}|{arm}|{sname}"] = row
                fmt = lambda x: f"{x[0]}/{x[1]} (p {sign_test(*x):.3f})"
                ps = f"{row['per_solved']:.3f}" if k else "n/a"
                lines.append(f"| {p} | {arm} | {sname} | {k}/{n} | {lo:.0%}–{hi:.0%} | {fmt(row['vs_one'])} | "
                             f"{fmt(row['vs_off'])} | {row['priced']:.3f} | {ps} | {row['calls']:.1f} | "
                             f"{row['rejections']:.2f} |")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "planning-vote.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / "planning-vote.json").write_text(json.dumps(out, indent=1))
    print(f"{len(rows)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-vote.md")


if __name__ == "__main__":
    main()
