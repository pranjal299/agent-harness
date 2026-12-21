"""placeholder_check on the top-level run (round 12).

Round 11 built the check for helpers. Here it runs on the lead itself (`placeholder_check.scope=all`)
in the two bench tasks where the lead writes the 24 tuning values on its own:
- planreport, `self` mode: the base benchreport policy, one session (the delegate bench's `self` arm);
- plangoal with the progress note: the same work split across up to three 20-step sessions.
Each pair runs on the tuning seeds (0-29) and the held-out seeds (100-129), with W/L per seed
against the same arm without the check. The sim's answer to the refusal is
`tasks.fix_tuning_placeholders` (re-read each flagged note with p=0.9, then rewrite the file).

Usage: PYTHONPATH=. python -m harness.planning.bench.placeholder --out docs/results
"""
from __future__ import annotations

import argparse
import json
import os
import time
from multiprocessing import Pool
from pathlib import Path

from harness.planning.bench import delegate, goal
from harness.planning.bench.run import sign_test, wilson

PROFS = ("weak", "mid", "strong")
TOP = "|+placeholder_check|placeholder_check.scope=all"
PAIRS = [  # (label, bench module, base arm, (config, mode|extra))
    ("planreport, lead reads itself", delegate, "self", ("recommended" + TOP, "self")),
    ("planreport, lead reads itself, no context aids", delegate, "self, no context aids",
     (delegate.BARE + TOP, "self")),
    ("plangoal, progress note", goal, "note", ("recommended" + goal.NOTE + TOP, {}, False)),
    ("plangoal, progress note, no context aids", goal, "note, no context aids",
     (goal.BARE + goal.NOTE + TOP, {}, False)),
]
# Since lead round 14 the preset sets scope=all, so goal's "note" arms already check the top-level run.
# The base arms here pin the helpers-only scope, so each pair still compares with and without the check.
HELPERS_ONLY = "|placeholder_check.scope=children"
for _i, (_label, _mod, _base, _spec) in enumerate(PAIRS):
    if _mod is goal:
        _cfg, _extra, _long = _mod.ARMS[_base]
        _mod.ARMS[_base + ", helpers only"] = (_cfg + HELPERS_ONLY, _extra, _long)
        PAIRS[_i] = (_label, _mod, _base + ", helpers only", _spec)
        _base = _base + ", helpers only"
    _mod.ARMS[_base + " +top check"] = _spec


def _job(a):
    i, arm, prof, seed = a
    mod = PAIRS[i][1]
    r = mod.episode(seed, prof, arm)
    return i, arm, prof, seed, {"success": r["success"], "cost": r["cost"]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--out", default="docs/results")
    a = ap.parse_args()
    sets = {"tuning": range(0, a.seeds), "held-out": range(100, 100 + a.seeds)}
    jobs = [(i, arm, p, s) for i, (_, _, base, _) in enumerate(PAIRS) for arm in (base, base + " +top check")
            for p in PROFS for ss in sets.values() for s in ss]
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        rows = pool.map(_job, jobs, chunksize=2)
    res = {(i, arm, p, s): r for i, arm, p, s, r in rows}
    lines = ["# placeholder_check on the top-level run", "",
             f"{len(rows)} episodes, simulated model, {time.time() - t0:.0f}s. Check = `placeholder_check` with "
             "`scope=all`. W/L is per seed against the same arm without the check. Tuning seeds 0..29, held-out "
             "seeds 100..129.", "",
             "| task | profile | seeds | without | with | 95% CI (with) | W/L | p | cost without $ | cost with $ |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    out = {}
    for i, (label, _, base, _) in enumerate(PAIRS):
        for p in PROFS:
            for sname, ss in sets.items():
                off = [res[(i, base, p, s)] for s in ss]
                on = [res[(i, base + " +top check", p, s)] for s in ss]
                k0, k1, n = sum(r["success"] for r in off), sum(r["success"] for r in on), len(ss)
                w = sum(1 for x, y in zip(off, on) if y["success"] and not x["success"])
                l = sum(1 for x, y in zip(off, on) if x["success"] and not y["success"])
                c0, c1 = sum(r["cost"] for r in off) / n, sum(r["cost"] for r in on) / n
                lo, hi = wilson(k1, n)
                out[f"{label}|{p}|{sname}"] = {"without": k0 / n, "with": k1 / n, "wins": w, "losses": l,
                                               "cost_without": c0, "cost_with": c1}
                lines.append(f"| {label} | {p} | {sname} | {k0}/{n} | {k1}/{n} | {lo:.0%}–{hi:.0%} | {w}/{l} | "
                             f"{sign_test(w, l):.3f} | {c0:.3f} | {c1:.3f} |")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "planning-placeholder-top.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / "planning-placeholder-top.json").write_text(json.dumps(out, indent=1))
    print(f"{len(rows)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-placeholder-top.md")


if __name__ == "__main__":
    main()
