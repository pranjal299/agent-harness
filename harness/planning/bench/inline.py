"""Short saved outputs written into the progress note itself (round 14).

The budget-stop note's harness part points to where the first output of each state-changing
command is saved; a new session must read that file to get, say, the benchmark's baseline. Round 10
found the harness-only note losing on weak (W/L 4/6 held out) partly because of that extra read.
With `budget_stop_note.inline_chars=N`, an output of at most N characters also goes into the note.
Here N = 4000 (the plangoal benchmark prints about 2-3k characters). Pairs per arm of the goal
bench, tuning seeds 0-29 and held-out seeds 100-129, W/L per seed against the same arm without.

Usage: PYTHONPATH=. python -m harness.planning.bench.inline --out docs/results
"""
from __future__ import annotations

import argparse
import json
import os
import time
from multiprocessing import Pool
from pathlib import Path

from harness.planning.bench import goal
from harness.planning.bench.run import sign_test, wilson

PROFS = ("weak", "mid", "strong")
INLINE = {"budget_stop_note.inline_chars": 4000}
BASES = ["note", "harness part only", "note, no context aids", "harness part only, no context aids"]
for _b in BASES:
    _cfg, _extra, _long = goal.ARMS[_b]
    goal.ARMS[_b + " +inline"] = (_cfg, {**_extra, **INLINE}, _long)


def _job(a):
    arm, prof, seed = a
    r = goal.episode(seed, prof, arm)
    return arm, prof, seed, {"success": r["success"], "cost": r["cost"], "steps": r.get("steps", 0)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/results")
    a = ap.parse_args()
    sets = {"tuning": range(0, 30), "held-out": range(100, 130)}
    jobs = [(arm, p, s) for b in BASES for arm in (b, b + " +inline") for p in PROFS
            for ss in sets.values() for s in ss]
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        rows = pool.map(_job, jobs, chunksize=2)
    res = {(arm, p, s): r for arm, p, s, r in rows}
    lines = ["# Short saved outputs inline in the progress note (plangoal)", "",
             f"{len(rows)} episodes, simulated model, {time.time() - t0:.0f}s. Inline = "
             "`budget_stop_note.inline_chars=4000`. W/L per seed against the same arm without it.", "",
             "| arm | profile | seeds | without | with | 95% CI (with) | W/L | p | cost without $ | cost with $ | steps without | steps with |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    out = {}
    for b in BASES:
        for p in PROFS:
            for sname, ss in sets.items():
                off = [res[(b, p, s)] for s in ss]
                on = [res[(b + " +inline", p, s)] for s in ss]
                n = len(ss)
                k0, k1 = sum(r["success"] for r in off), sum(r["success"] for r in on)
                w = sum(1 for x, y in zip(off, on) if y["success"] and not x["success"])
                l = sum(1 for x, y in zip(off, on) if x["success"] and not y["success"])
                avg = lambda rs, f: sum(r[f] for r in rs) / n
                lo, hi = wilson(k1, n)
                out[f"{b}|{p}|{sname}"] = {"without": k0 / n, "with": k1 / n, "wins": w, "losses": l,
                                           "cost_without": avg(off, "cost"), "cost_with": avg(on, "cost")}
                lines.append(f"| {b} | {p} | {sname} | {k0}/{n} | {k1}/{n} | {lo:.0%}–{hi:.0%} | {w}/{l} | "
                             f"{sign_test(w, l):.3f} | {avg(off, 'cost'):.3f} | {avg(on, 'cost'):.3f} | "
                             f"{avg(off, 'steps'):.1f} | {avg(on, 'steps'):.1f} |")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "planning-inline.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / "planning-inline.json").write_text(json.dumps(out, indent=1))
    print(f"{len(rows)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-inline.md")


if __name__ == "__main__":
    main()
