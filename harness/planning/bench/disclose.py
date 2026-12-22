"""finish_disclosure across families (round 32): does the harness-written list name the problem
when a run that claims done has in fact failed, and stay quiet when it succeeded?

Recommended preset + finish_disclosure, and on planlist also without the to-do gate and
recitation (where early finishes get through). weak/mid/strong, seeds 0-9 and 100-109. Only runs
that finished (claimed done) count. 'Caught' = a failed run whose summary carries the list;
'false note' = a successful run that carries it.

Usage: PYTHONPATH=. python -m harness.planning.bench.disclose --out docs/results
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import tempfile
import time
from collections import Counter
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

from evals.simmodel import PROFILES, SimModel
from evals.suite import FAMILIES, config_by_name
from harness.agent import Agent, SimClock

SETUPS = {  # name: (family, preset)
    "planlist, no to-do gate": ("planlist", "recommended-todo_gate-todo_recitation+finish_disclosure"),
    "planlist": ("planlist", "recommended+finish_disclosure"),
    "checklist": ("checklist", "recommended+finish_disclosure+inert_check"),
    "benchreport": ("benchreport", "recommended+finish_disclosure"),
    "bugfix_hard": ("bugfix_hard", "recommended+finish_disclosure"),
    "heldvalue": ("heldvalue", "recommended+finish_disclosure"),
    "mcpfaults": ("mcpfaults", "recommended+finish_disclosure"),
    "rulekeep": ("rulekeep", "recommended+finish_disclosure"),
    "stopwork": ("stopwork", "recommended+finish_disclosure"),
}
PROFS = ("weak", "mid", "strong")
SEEDS = list(range(0, 10)) + list(range(100, 110))


def kind(line: str) -> str:
    for key, name in (("to-do", "open to-do"), ("no evidence on disk", "request item missing"),
                      ("before any change", "check passed at start"), ("no test", "never checked"),
                      ("after the last", "edited after check"), ("failed call", "failed call")):
        if key in line:
            return name
    return "other"


def episode(setup: str, prof: str, seed: int) -> dict:
    fam, preset = SETUPS[setup]
    task = FAMILIES[fam](seed)
    ws = Path(tempfile.mkdtemp(prefix="disc-"))
    try:
        task.setup(ws)
        cfg = replace(config_by_name(preset), max_steps=task.max_steps, context_window=PROFILES[prof].window)
        catalog = task.catalog_for(cfg) if hasattr(task, "catalog_for") else task.catalog()
        model = SimModel(task, PROFILES[prof], seed=seed)
        model.workspace = str(ws)
        agent = Agent(model, ws, cfg, verifier=task.verifier(ws), catalog=catalog, skills=task.skills(),
                      task_hooks=task.hooks(ws), clock=SimClock(), seed=seed)
        res = agent.run(task.prompt())
        ok = bool(task.check(ws, res)) and (task.hidden_ok(ws) if hasattr(task, "hidden_ok") else True)
        return {"finished": res.finished, "success": ok, "lines": res.stats.get("disclosures", [])}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _job(a):
    return a, episode(*a)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/results")
    a = ap.parse_args()
    jobs = [(s, p, x) for s in SETUPS for p in PROFS for x in SEEDS]
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        res = dict(pool.map(_job, jobs, chunksize=4))
    lines = ["# finish_disclosure: does the harness's list name what a claimed-done run left wrong?", "",
             f"{len(res)} episodes, simulated model, {time.time() - t0:.0f}s, weak/mid/strong pooled. Only runs that "
             "claimed done. Caught = failed runs whose summary carries the list; false note = successful runs that "
             "carry it.", "",
             "| setup | finished runs | failed among them | caught | successful | false note | kinds of line (failed runs) | kinds (successful) |",
             "|---|---|---|---|---|---|---|---|"]
    out = {}
    for s in SETUPS:
        rs = [res[(s, p, x)] for p in PROFS for x in SEEDS if res[(s, p, x)]["finished"]]
        bad = [r for r in rs if not r["success"]]
        good = [r for r in rs if r["success"]]
        caught = sum(1 for r in bad if r["lines"])
        false = sum(1 for r in good if r["lines"])
        kb = Counter(kind(l) for r in bad for l in r["lines"])
        kg = Counter(kind(l) for r in good for l in r["lines"])
        out[s] = {"finished": len(rs), "failed": len(bad), "caught": caught, "good": len(good), "false": false,
                  "kinds_failed": dict(kb), "kinds_good": dict(kg)}
        fmt = lambda c: ", ".join(f"{k} {v}" for k, v in c.most_common()) or "–"
        lines.append(f"| {s} | {len(rs)} | {len(bad)} | {caught}/{len(bad)} | {len(good)} | {false}/{len(good)} | "
                     f"{fmt(kb)} | {fmt(kg)} |")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "planning-disclose.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / "planning-disclose.json").write_text(json.dumps(out, indent=1))
    print(f"{len(res)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-disclose.md")


if __name__ == "__main__":
    main()
