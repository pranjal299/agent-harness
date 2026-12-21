"""Effort-curve health check: success by profile (weak, mid, strong) per family on one preset.

A capable-model profile should do at least as well as a weaker one. A family whose curve is flat or falls
(strong not above weak) points to a grader or task error, or to a family that cannot separate profiles, and is
listed for audit (Eugene Yan, NeurIPS 2026 keynote: effort curves as an eval health check).

Labels per family (the profiles run the same instances, so point estimates are compared directly):
- ok: strong above weak, mid not more than DIP below weak;
- saturated: every profile at or above SATURATED, so the family cannot rank profiles, nor show a harness gain,
  on this preset (no headroom);
- floor: every profile at or below FLOOR: no signal on this preset (plangoal on minimal, by design);
- flat: strong equal to weak, between floor and saturation -> audit;
- falling: weak above strong -> audit;
- dip: mid more than DIP below weak (a non-monotone curve) -> audit.
Intervals are printed for reading; with 20 seeds a rising curve rarely clears them, and a rise is not a fault.

Usage: python -m evals.health [--config recommended] [--seeds 20] [--out results/health]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from evals.stats import wilson

PROFILES = ("weak", "mid", "strong")
SATURATED = 0.95
DIP = 0.10
FLOOR = 0.05
AUDIT = ("flat", "falling", "dip")


def curve(eps: list[dict], config: str) -> dict[str, dict[str, tuple[float, float, float, int]]]:
    """family -> profile -> (rate, lo, hi, n)."""
    out: dict = {}
    for e in eps:
        if e.get("config") != config:
            continue
        out.setdefault(e["family"], {}).setdefault(e["profile"], []).append(bool(e["success"]))
    res = {}
    for fam, by in out.items():
        res[fam] = {}
        for p in PROFILES:
            xs = by.get(p, [])
            if xs:
                lo, hi = wilson(sum(xs), len(xs))
                res[fam][p] = (sum(xs) / len(xs), lo, hi, len(xs))
    return res


def label(c: dict[str, tuple]) -> str:
    if not all(p in c for p in PROFILES):
        return "incomplete"
    w, m, s = (c[p] for p in PROFILES)
    if min(w[0], m[0], s[0]) >= SATURATED:
        return "saturated"
    if max(w[0], m[0], s[0]) <= FLOOR:
        return "floor"
    if w[0] > s[0]:
        return "falling"
    if s[0] == w[0]:
        return "flat"
    if m[0] < w[0] - DIP:
        return "dip"
    return "ok"


def report(cv: dict) -> dict[str, str]:
    return {fam: label(c) for fam, c in sorted(cv.items())}


def markdown(cv: dict, labels: dict, config: str) -> str:
    lines = [f"Effort curve on `{config}`: success by profile with 95% Wilson intervals.", "",
             "| family | weak | mid | strong | label |", "|---|---|---|---|---|"]
    for fam in sorted(cv):
        cells = []
        for p in PROFILES:
            r = cv[fam].get(p)
            cells.append(f"{r[0]:.0%} [{r[1]:.0%}, {r[2]:.0%}]" if r else "n/a")
        lines.append(f"| {fam} | " + " | ".join(cells) + f" | {labels[fam]} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="recommended")
    ap.add_argument("--families", default="")
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--start-seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("results/health"))
    a = ap.parse_args(argv)
    from evals.ablate import run
    from evals.suite import FAMILIES

    fams = a.families.split(",") if a.families else list(FAMILIES)
    seeds = list(range(a.start_seed, a.start_seed + a.seeds))
    path = run(fams, list(PROFILES), seeds, 1, [a.config], a.out, workers=a.workers)
    eps = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
    eps = [e for e in eps if e["family"] in fams and e["seed"] in set(seeds)]
    cv = curve(eps, a.config)
    labels = report(cv)
    md = markdown(cv, labels, a.config)
    (a.out / "health.md").write_text(md)
    (a.out / "health.json").write_text(json.dumps({"config": a.config, "labels": labels,
                                                    "curve": {f: {p: list(v) for p, v in c.items()} for f, c in cv.items()}},
                                                   indent=1))
    print(md)


if __name__ == "__main__":
    main()
