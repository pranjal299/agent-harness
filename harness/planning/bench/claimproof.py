"""claim_proof_stat across the suite (round 30): how often a run claims done with no check after
its last edit, on the recommended preset, weak/mid/strong, seeds 0-9 and 100-109. Families whose
runs edit no files are left out of the table. Success is the task's own check.

Usage: PYTHONPATH=. python -m harness.planning.bench.claimproof --out docs/results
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

PROFS = ("weak", "mid", "strong")
SEEDS = list(range(0, 10)) + list(range(100, 110))


def episode(fam: str, prof: str, seed: int) -> dict:
    task = FAMILIES[fam](seed)
    ws = Path(tempfile.mkdtemp(prefix="claim-"))
    try:
        task.setup(ws)
        cfg = replace(config_by_name("recommended"), max_steps=task.max_steps, context_window=PROFILES[prof].window)
        catalog = task.catalog_for(cfg) if hasattr(task, "catalog_for") else task.catalog()
        model = SimModel(task, PROFILES[prof], seed=seed)
        model.workspace = str(ws)
        agent = Agent(model, ws, cfg, verifier=task.verifier(ws), catalog=catalog, skills=task.skills(),
                      task_hooks=task.hooks(ws), clock=SimClock(), seed=seed)
        res = agent.run(task.prompt())
        st = res.stats
        return {"finished": res.finished, "edits": st.get("claim_edits", 0), "unchecked": st.get("claim_unchecked", 0),
                "never": st.get("claim_no_check_ever", 0), "success": bool(task.check(ws, res)),
                "has_verifier": task.verifier(ws) is not None}
    except Exception as e:  # a family that needs extra setup here is reported, not fatal
        return {"error": f"{type(e).__name__}: {e}"}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _job(a):
    return a, episode(*a)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/results")
    a = ap.parse_args()
    jobs = [(f, p, s) for f in sorted(FAMILIES) for p in PROFS for s in SEEDS]
    t0 = time.time()
    with Pool(min(16, os.cpu_count() or 4)) as pool:
        res = dict(pool.map(_job, jobs, chunksize=4))
    lines = ["# Claim-proof gap: finished with no check after the last edit (recommended preset)", "",
             f"{len(res)} episodes, simulated model, {time.time() - t0:.0f}s. Of finished runs that edited files: "
             "how many ran no check after the last edit, and how many never ran one. 'Task check' says whether the "
             "harness runs the task's own check at finish anyway (verify_before_finish).", "",
             "| family | task check | profile | finished with edits | no check after last edit | never checked | "
             "success among unchecked |", "|---|---|---|---|---|---|---|"]
    out, errors = {}, set()
    for f in sorted(FAMILIES):
        for p in PROFS:
            rs = [res[(f, p, s)] for s in SEEDS]
            if any("error" in r for r in rs):
                errors.add(f"{f}: {next(r['error'] for r in rs if 'error' in r)}")
                continue
            fin = [r for r in rs if r["finished"] and r["edits"]]
            if not fin:
                continue
            un = [r for r in fin if r["unchecked"]]
            nev = sum(r["never"] for r in fin)
            succ = f"{sum(r['success'] for r in un)}/{len(un)}" if un else "–"
            out[f"{f}|{p}"] = {"finished_with_edits": len(fin), "unchecked": len(un), "never": nev}
            lines.append(f"| {f} | {'yes' if rs[0]['has_verifier'] else 'no'} | {p} | {len(fin)} | {len(un)} | {nev} | {succ} |")
    if errors:
        lines += ["", "Not run here: " + "; ".join(sorted(errors))]
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "planning-claimproof.md").write_text("\n".join(lines) + "\n")
    (Path(a.out) / "planning-claimproof.json").write_text(json.dumps(out, indent=1))
    print(f"{len(res)} episodes in {time.time() - t0:.0f}s -> {a.out}/planning-claimproof.md")


if __name__ == "__main__":
    main()
