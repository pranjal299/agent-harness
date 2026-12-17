"""Tool error census: every tool error across the eval families, sorted by class.

Runs the full config on every family and profile, then prints error counts per family and
class, and every distinct 'unknown' error (each one is either a missing rule or a harness bug).

    python -m harness.tools.bench.error_census --seeds 20
"""
from __future__ import annotations

import argparse
import os
from collections import Counter, defaultdict

from harness.config import HarnessConfig
from harness.tools import errors as E


def main(seeds: int, profiles: list[str]) -> str:
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    import evals.runner as R
    from harness.tools.bench.ablate import families

    seen: list[tuple[str, str, str]] = []
    orig = E.ToolErrorClasses.record
    current = {"fam": ""}

    def rec(self, agent, tool, out):
        cls = orig(self, agent, tool, out)
        seen.append((current["fam"], tool, cls if cls != "unknown" else "unknown:" + out[:160].replace("\n", " ")))
        return cls

    E.ToolErrorClasses.record = rec
    by_fam: dict[str, Counter] = defaultdict(Counter)
    calls: Counter = Counter()
    try:
        for fam, cls in sorted(families().items()):
            current["fam"] = fam
            for prof in profiles:
                for s in range(seeds):
                    r = R.run_episode(cls, s, HarnessConfig.full(), prof)
                    calls[fam] += r["stats"].get("tool_calls", 0)
    finally:
        E.ToolErrorClasses.record = orig
    unknown: Counter = Counter()
    for fam, tool, c in seen:
        if c.startswith("unknown:"):
            unknown[(fam, tool, c[8:])] += 1
            c = "unknown"
        by_fam[fam][c] += 1
    cols = list(E.CLASSES)
    lines = ["| family | tool calls | errors | " + " | ".join(cols) + " |", "|---" * (len(cols) + 3) + "|"]
    tot = Counter()
    for fam in sorted(calls):
        row = by_fam[fam]
        tot.update(row)
        lines.append(f"| {fam} | {calls[fam]} | {sum(row.values())} | " + " | ".join(str(row[c]) for c in cols) + " |")
    lines.append(f"| all | {sum(calls.values())} | {sum(tot.values())} | " + " | ".join(str(tot[c]) for c in cols) + " |")
    lines.append("\nDistinct unknown errors (family, tool, count, text):")
    for (fam, tool, text), n in unknown.most_common():
        lines.append(f"- {fam} | {tool} | {n} | {text}")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--profiles", default="weak,mid,strong")
    a = ap.parse_args()
    print(main(a.seeds, a.profiles.split(",")))
