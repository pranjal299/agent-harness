"""Efficiency regression check for the tool-layer families.

Scaffold changes often raise cost without raising success (ideas log: efficiency regression
tests in CI). This pins, per family and profile, success and the mean input tokens, steps,
tool calls and cost of the full config, and fails when a change makes them worse beyond a
tolerance. Lower is fine: update the baseline on purpose when a change is meant to cost more
(or when it got cheaper, to lock the gain in).

    python -m harness.tools.bench.efficiency --check     # exit 1 on a regression
    python -m harness.tools.bench.efficiency --update    # rewrite the baseline
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from harness.config import HarnessConfig

BASELINE = Path(__file__).with_name("efficiency_baseline.json")
FAMILIES = ("tools_catalog", "tools_long_output")
SEEDS = 20
PROFILES = ("weak", "mid", "strong")
METRICS = ("input_tokens", "steps", "tool_calls", "cost")
TOLERANCE = 0.05  # 5% worse on a mean metric fails
SUCCESS_SLACK = 1  # one fewer success out of SEEDS fails only if more than this


def measure(config: HarnessConfig | None = None, families=FAMILIES, seeds: int = SEEDS, profiles=PROFILES) -> dict:
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    import evals.runner as R
    from harness.tools.bench.ablate import families as all_families
    fams = all_families()
    cfg = config or HarnessConfig.full()
    out: dict = {}
    for fam in families:
        for prof in profiles:
            rs = [R.run_episode(fams[fam], s, cfg, prof) for s in range(seeds)]
            out[f"{fam}/{prof}"] = {
                "success": sum(r["success"] for r in rs),
                "input_tokens": round(sum(r["input_tokens"] for r in rs) / seeds, 1),
                "steps": round(sum(r["steps"] for r in rs) / seeds, 3),
                "tool_calls": round(sum(r["stats"].get("tool_calls", 0) for r in rs) / seeds, 3),
                "cost": round(sum(r["cost"] for r in rs) / seeds, 6),
            }
    return out


def compare(base: dict, now: dict) -> list[str]:
    problems = []
    for key, b in base.items():
        n = now.get(key)
        if n is None:
            problems.append(f"{key}: missing from this run")
            continue
        if n["success"] < b["success"] - SUCCESS_SLACK:
            problems.append(f"{key}: success {b['success']} -> {n['success']}")
        for m in METRICS:
            if b[m] > 0 and n[m] > b[m] * (1 + TOLERANCE):
                problems.append(f"{key}: {m} {b[m]} -> {n[m]} (+{n[m] / b[m] - 1:.0%})")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--update", action="store_true")
    a = ap.parse_args(argv)
    now = measure()
    if a.update:
        BASELINE.write_text(json.dumps(now, indent=1, sort_keys=True) + "\n")
        print(f"wrote {BASELINE.name}")
        return 0
    problems = compare(json.loads(BASELINE.read_text()), now)
    print("\n".join(problems) if problems else "no efficiency regressions")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
