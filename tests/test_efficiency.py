"""Efficiency regression guard: pinned simulated episodes must not get more expensive.

Scaffold changes often raise tokens or turns without raising success, so this test fails when
input tokens, steps or tool calls on pinned episodes grow more than 10% over the stored baseline,
or when success drops. Regenerate after an intended change with:

    python -m tests.test_efficiency --update
"""
import json
import sys
import unittest
from pathlib import Path

BASELINE = Path(__file__).with_name("efficiency_baseline.json")
PINNED = [("bugfix", s, cfg, prof) for s in (0, 1, 2) for cfg in ("full",) for prof in ("strong", "weak")]
TOLERANCE = 0.10


def measure() -> dict:
    from evals.runner import run_episode
    from evals.suite import FAMILIES, config_by_name

    out = {}
    for fam, seed, cfg, prof in PINNED:
        if fam not in FAMILIES:
            continue
        r = run_episode(FAMILIES[fam], seed, config_by_name(cfg), prof)
        out[f"{fam}/{seed}/{cfg}/{prof}"] = {"success": r["success"], "input_tokens": r["input_tokens"],
                                             "steps": r["steps"], "tool_calls": r["stats"].get("tool_calls", 0)}
    return out


class EfficiencyTest(unittest.TestCase):
    def test_no_cost_regression(self):
        if not BASELINE.exists():
            self.skipTest("no baseline yet")
        base = json.loads(BASELINE.read_text())
        now = measure()
        problems = []
        for k, b in base.items():
            n = now.get(k)
            if n is None:
                continue
            if b["success"] and not n["success"]:
                problems.append(f"{k}: success lost")
            for m in ("input_tokens", "steps", "tool_calls"):
                if n[m] > b[m] * (1 + TOLERANCE) + 2:
                    problems.append(f"{k}: {m} {b[m]} -> {n[m]}")
        self.assertFalse(problems, "Efficiency regressions (run with --update if intended):\n" + "\n".join(problems))


if __name__ == "__main__":
    if "--update" in sys.argv:
        BASELINE.write_text(json.dumps(measure(), indent=1, sort_keys=True) + "\n")
        print(f"wrote {BASELINE}")
    else:
        unittest.main()
