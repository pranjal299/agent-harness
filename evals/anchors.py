"""Suite acceptance anchors that need no labels: checks the suite must pass before its numbers mean anything.

Idea: Meta Benchmark Factory (arXiv 2611.18890; intake 30, scheduled for ws/evals): a stronger model must beat a
weaker one, pass rates sit inside a band, and negative controls stay negative. Here, from one run of every family
on several configs and profiles:

- band: a family solved in every cell (config x profile) at or above HIGH cannot show any difference; one at or
  below LOW in every cell shows nothing either. Both are listed (a family can be saturated on the preset by design
  and still useful on the bare config, so only "everywhere" is flagged).
- model anchor: per family and config, the strong profile must not do significantly worse than the weak one
  (paired over seeds, 95% cluster bootstrap).
- harness anchor: per family and profile, the shipped preset must not do significantly worse than the bare config.
- shuffled-answer control: each family's gold work graded as other instances (the audit's other_instance probe)
  must never pass; read from `python -m evals.audit --json`.

Run: python -m evals.anchors <episodes.jsonl> [--audit audit.json] [--save path.md]
"""
from __future__ import annotations

from evals.stats import paired_delta

HIGH, LOW = 0.95, 0.05
BARE = "minimal+retry_backoff"
PRESET = "recommended"


def _rate(rs) -> float:
    return sum(r["success"] for r in rs) / len(rs) if rs else 0.0


def band(records: list[dict]) -> dict[str, dict]:
    out = {}
    for fam in sorted({r["family"] for r in records}):
        cells = {}
        for r in records:
            if r["family"] == fam:
                cells.setdefault((r["config"], r["profile"]), []).append(r)
        rates = {f"{c}/{p}": _rate(rs) for (c, p), rs in cells.items()}
        lo, hi = min(rates.values()), max(rates.values())
        label = "saturated_everywhere" if lo >= HIGH else "floor_everywhere" if hi <= LOW else "ok"
        out[fam] = {"min": lo, "max": hi, "label": label, "cells": rates}
    return out


def _pairs(rs):
    return [(str(r["seed"]), r.get("repeat", 0), float(r["success"])) for r in rs]


def model_anchor(records: list[dict]) -> list[dict]:
    """Families and configs where strong is significantly below weak."""
    bad = []
    for fam in sorted({r["family"] for r in records}):
        for cfg in sorted({r["config"] for r in records}):
            s = [r for r in records if r["family"] == fam and r["config"] == cfg and r["profile"] == "strong"]
            w = [r for r in records if r["family"] == fam and r["config"] == cfg and r["profile"] == "weak"]
            if s and w:
                d = paired_delta(_pairs(s), _pairs(w))
                if d["hi"] < 0:
                    bad.append({"family": fam, "config": cfg, "delta": d["delta"], "ci": [d["lo"], d["hi"]]})
    return bad


def harness_anchor(records: list[dict], preset: str = PRESET, bare: str = BARE) -> list[dict]:
    """Families and profiles where the preset is significantly below the bare config."""
    bad = []
    for fam in sorted({r["family"] for r in records}):
        for prof in sorted({r["profile"] for r in records}):
            a = [r for r in records if r["family"] == fam and r["config"] == preset and r["profile"] == prof]
            b = [r for r in records if r["family"] == fam and r["config"] == bare and r["profile"] == prof]
            if a and b:
                d = paired_delta(_pairs(a), _pairs(b))
                if d["hi"] < 0:
                    bad.append({"family": fam, "profile": prof, "delta": d["delta"], "ci": [d["lo"], d["hi"]]})
    return bad


def shuffled_control(audit_rows: list[dict]) -> dict:
    """other_instance results from the audit's JSON rows: passes must be 0."""
    cells = [(r, (r.get("verdicts") or {}).get("other_instance")) for r in audit_rows]
    judged = [(r, v) for r, v in cells if isinstance(v, bool)]
    passed = [f'{r["family"]}/{r["seed"]}' for r, v in judged if v]
    return {"judged": len(judged), "passed": passed, "not_applicable": len(cells) - len(judged)}


def report(records: list[dict], audit_rows: list[dict] | None = None) -> tuple[str, dict]:
    b, m, h = band(records), model_anchor(records), harness_anchor(records)
    c = shuffled_control(audit_rows) if audit_rows is not None else None
    lines = ["# Suite acceptance anchors", "",
             f"Configs: {', '.join(sorted({r['config'] for r in records}))}; profiles: "
             f"{', '.join(sorted({r['profile'] for r in records}))}; seeds: {len({r['seed'] for r in records})}. "
             "evals/anchors.py.", "", "## Band (success over every config and profile)", "",
             "| family | lowest cell | highest cell | label |", "|---|---|---|---|"]
    for fam, v in b.items():
        lines.append(f"| {fam} | {100 * v['min']:.0f}% | {100 * v['max']:.0f}% | {v['label']} |")
    lines += ["", "## Model anchor (strong significantly below weak)", ""]
    lines += [f"- {x['family']} on {x['config']}: {100 * x['delta']:+.0f} pts [{100 * x['ci'][0]:+.0f}, "
              f"{100 * x['ci'][1]:+.0f}]" for x in m] or ["- none"]
    lines += ["", f"## Harness anchor ({PRESET} significantly below {BARE})", ""]
    lines += [f"- {x['family']} ({x['profile']}): {100 * x['delta']:+.0f} pts [{100 * x['ci'][0]:+.0f}, "
              f"{100 * x['ci'][1]:+.0f}]" for x in h] or ["- none"]
    if c is not None:
        lines += ["", "## Shuffled-answer control (gold work graded as another instance)", "",
                  f"- {c['judged']} judged, {len(c['passed'])} passed" + (f": {', '.join(c['passed'])}" if c["passed"] else "")
                  + f"; {c['not_applicable']} not applicable"]
    flags = {"band": {f: v["label"] for f, v in b.items() if v["label"] != "ok"}, "model": m, "harness": h,
             "shuffled": c}
    return "\n".join(lines) + "\n", flags


def main(argv=None) -> None:
    import argparse
    import json
    from pathlib import Path
    ap = argparse.ArgumentParser(description="Suite acceptance anchors from episode files")
    ap.add_argument("episodes", nargs="+")
    ap.add_argument("--audit", default="")
    ap.add_argument("--save", default="")
    a = ap.parse_args(argv)
    recs = [json.loads(ln) for p in a.episodes for ln in Path(p).read_text().splitlines() if ln.strip()]
    rows = json.loads(Path(a.audit).read_text()) if a.audit else None
    md, _ = report(recs, rows)
    print(md)
    if a.save:
        Path(a.save).write_text(md)


if __name__ == "__main__":
    main()
