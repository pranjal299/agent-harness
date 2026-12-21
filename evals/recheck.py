"""Recheck flag leads from the sensitivity map on more seeds, tuning and held-out.

The sensitivity map runs 2 seeds per profile, so one episode moves a family's success by 17%: its rows are leads,
not findings. This reruns base vs base-with-one-flag-flipped on `--seeds` tuning seeds (from 0) and as many
held-out seeds (from `--held-start`, default 100) per profile, on the families the map lists for the flag, and
reports paired success and cost deltas with cluster-bootstrap CIs for each seed set.

A change "holds" when both seed sets give a CI on the same side of zero; anything else does not hold. Results go
to evals/data/flag_rechecks.json with --save, and the cost-only report marks every row it has rechecked.

Usage:
  python -m evals.recheck --leads                 # every lead in the cost-only report
  python -m evals.recheck --flags batched_clearing --families checklist,needle
"""
from __future__ import annotations

import argparse
import json
import sys
from multiprocessing import Pool
from pathlib import Path

from evals.stats import paired_delta

RECHECK_PATH = Path(__file__).parent / "data" / "flag_rechecks.json"
LEAD_KINDS = ("success only rises when off", "adds cost, no outcome change")
PROFILES = ("weak", "mid", "strong")


def families_for_flag(m: dict, n_cost: int = 3) -> list[str]:
    """Families to recheck a flag on: where success rose with the flag off (the lead itself), else where the map
    saw an outcome change, else its largest cost changes."""
    rose = sorted(f for f, v in (m.get("success") or {}).items() if v > 0)
    if rose:
        return rose
    if m.get("outcome"):
        return sorted(m["outcome"])
    costs = m.get("cost") or {}
    return sorted(sorted(costs, key=lambda f: -abs(costs[f]))[:n_cost])


def leads(mp: dict, families: list[str]) -> dict[str, list[str]]:
    from evals.sensitivity import cost_loo

    return {r["flag"]: families_for_flag(mp[r["flag"]]) for r in cost_loo(mp, families) if r["kind"] in LEAD_KINDS}


def flipped(base: str, flag: str) -> str:
    from evals.sensitivity import flips

    return flips(base, [flag])[0]


def _key(r: dict) -> tuple:
    return (r["family"], r["seed"], r["config"], r["profile"])


def _job(a: tuple) -> dict:
    from evals.ablate import _job as run

    family, seed, cfg, prof = a
    r = run((family, seed, 0, cfg, prof))
    return {k: r[k] for k in ("family", "seed", "profile", "config", "success", "cost", "steps")}


def summarize(rows: list[dict], base: str, cand: str, family: str, seeds: list[int]) -> dict:
    s = set(seeds)

    def sel(cfg: str, k: str) -> list:
        return [(f"{r['seed']}-{r['profile']}", 0, float(r[k])) for r in rows
                if r["family"] == family and r["seed"] in s and r["config"] == cfg]

    d = paired_delta(sel(cand, "success"), sel(base, "success"))
    c = paired_delta(sel(cand, "cost"), sel(base, "cost"))
    b = sel(base, "cost")
    bc = sum(v for *_, v in b) / max(1, len(b))
    rel = (lambda x: x / bc) if bc else (lambda x: 0.0)
    return {"success": round(d["delta"], 4), "success_ci": [round(d["lo"], 4), round(d["hi"], 4)],
            "cost": round(rel(c["delta"]), 4), "cost_ci": [round(rel(c["lo"]), 4), round(rel(c["hi"]), 4)],
            "pairs": d["pairs"]}


def holds(a: dict, b: dict, key: str) -> str:
    """'up', 'down' or 'no': whether both seed sets agree on the side of zero for `key`."""
    for side, test in (("up", lambda ci: ci[0] > 0), ("down", lambda ci: ci[1] < 0)):
        if test(a[key + "_ci"]) and test(b[key + "_ci"]):
            return side
    return "no"


def recheck(plan: dict[str, list[str]], base: str, seeds: int, held_start: int, out: Path,
            workers: int = 4) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    path = out / "episodes.jsonl"
    rows = [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []
    done = {_key(r) for r in rows}
    tune = list(range(seeds))
    held = list(range(held_start, held_start + seeds))
    jobs = set()
    for flag, fams in plan.items():
        cand = flipped(base, flag)
        for f in fams:
            for cfg in (base, cand):
                for p in PROFILES:
                    for s in tune + held:
                        if (f, s, cfg, p) not in done:
                            jobs.add((f, s, cfg, p))
    print(f"{len(jobs)} episodes to run", file=sys.stderr)
    if jobs:
        with Pool(workers) as pool, path.open("a") as fh:
            for r in pool.imap_unordered(_job, sorted(jobs), chunksize=4):
                fh.write(json.dumps(r) + "\n")
                fh.flush()
                rows.append(r)
    result = {}
    for flag, fams in plan.items():
        cand = flipped(base, flag)
        per = {}
        for f in fams:
            t = summarize(rows, base, cand, f, tune)
            h = summarize(rows, base, cand, f, held)
            per[f] = {"tuning": t, "held_out": h, "success": holds(t, h, "success"), "cost": holds(t, h, "cost")}
        result[flag] = {"flip": cand, "seeds": {"tuning": [tune[0], tune[-1]], "held_out": [held[0], held[-1]]},
                        "families": per}
    return result


def markdown(res: dict) -> str:
    def pct(x: float) -> str:
        return f"{x * 100:+.1f}%"

    out = ["| flag | family | success, tuning | success, held-out | holds | cost, tuning | cost, held-out | holds |",
           "|---|---|---|---|---|---|---|---|"]
    for flag, r in sorted(res.items()):
        for f, v in sorted(r["families"].items()):
            t, h = v["tuning"], v["held_out"]
            out.append(f"| {r['flip']} | {f} | {pct(t['success'])} [{pct(t['success_ci'][0])}, {pct(t['success_ci'][1])}] "
                       f"| {pct(h['success'])} [{pct(h['success_ci'][0])}, {pct(h['success_ci'][1])}] | {v['success']} "
                       f"| {pct(t['cost'])} | {pct(h['cost'])} | {v['cost']} |")
    return "\n".join(out) + "\n"


def load(path: Path = RECHECK_PATH) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="recommended")
    ap.add_argument("--flags", default="")
    ap.add_argument("--families", default="", help="comma list; default: the families the map lists per flag")
    ap.add_argument("--leads", action="store_true", help="recheck every lead in the cost-only report")
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--held-start", type=int, default=100)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("results/recheck"))
    ap.add_argument("--save", action="store_true", help="merge into evals/data/flag_rechecks.json")
    a = ap.parse_args(argv)
    from evals.sensitivity import MAP_PATH

    m = json.loads(MAP_PATH.read_text())
    mp, fams_all = m["flags"], m["meta"]["families"]
    plan = leads(mp, fams_all) if a.leads else {}
    for f in filter(None, a.flags.split(",")):
        plan[f] = a.families.split(",") if a.families else families_for_flag(mp.get(f, {}))
    if not plan:
        ap.error("nothing to recheck: give --flags or --leads")
    res = recheck(plan, a.base, a.seeds, a.held_start, a.out, a.workers)
    (a.out / "recheck.md").write_text(markdown(res))
    print(markdown(res))
    if a.save:
        saved = load()
        for flag, r in res.items():  # merge families into an earlier recheck of the same flag and seeds
            old = saved.get(flag)
            if old and old.get("seeds") == r["seeds"] and old.get("flip") == r["flip"]:
                old["families"].update(r["families"])
            else:
                saved[flag] = r
        RECHECK_PATH.write_text(json.dumps(saved, indent=1, sort_keys=True) + "\n")
        from evals.sensitivity import write_cost_loo

        write_cost_loo()


if __name__ == "__main__":
    main()
