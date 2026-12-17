"""Tool list census: how stable the tool list is between turns, and what each offered tool costs.

  - stability: per model request, is the tool list byte-identical to the previous request in
    the same episode, appended to, or changed (a changed list breaks the prompt cache)
  - usage: schema tokens per tool, turns offered, calls made, and families that call it

    python -m harness.tools.bench.tool_usage --seeds 5
"""
from __future__ import annotations

import argparse
import json
import os
from collections import Counter, defaultdict

from harness import tokens
from harness.config import HarnessConfig


def main(seeds: int, profiles: list[str]) -> str:
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    import evals.runner as R
    import evals.simmodel as S
    import harness.agent as A
    from harness.tools.bench.ablate import families

    offered: Counter = Counter()
    called: Counter = Counter()
    schema_tok: dict[str, int] = {}
    fams_called: dict[str, set] = defaultdict(set)
    stab: Counter = Counter()
    cur: dict = {}
    orig_complete, orig_exec = S.SimModel.complete, A.Agent._execute_call

    def complete(self, req):
        if req.purpose != "compact":
            names = [json.dumps(t.render(req.tool_examples), sort_keys=True) for t in req.tools]
            prev, psys = cur.get("prev"), cur.get("sys")
            if prev is not None:
                same_conv = psys == req.system  # a sub-agent's request is a different conversation
                if not same_conv:
                    stab["other conversation (sub-agent)"] += 1
                elif names == prev:
                    stab["same"] += 1
                elif names[:len(prev)] == prev:
                    stab["appended"] += 1
                else:
                    stab["changed: " + cur["fam"]] += 1
            cur["prev"], cur["sys"] = names, req.system
            for t in req.tools:
                offered[t.name] += 1
                schema_tok[t.name] = tokens.count(json.dumps(t.render(req.tool_examples)))
        return orig_complete(self, req)

    def execute(self, call):
        called[call.name] += 1
        fams_called[call.name].add(cur["fam"])
        return orig_exec(self, call)

    S.SimModel.complete, A.Agent._execute_call = complete, execute
    try:
        for fam, cls in sorted(families().items()):
            cur["fam"] = fam
            for prof in profiles:
                for s in range(seeds):
                    cur["prev"] = cur["sys"] = None
                    R.run_episode(cls, s, HarnessConfig.full(), prof)
    finally:
        S.SimModel.complete, A.Agent._execute_call = orig_complete, orig_exec
    lines = ["Tool list between consecutive requests: " + ", ".join(f"{k} {v}" for k, v in sorted(stab.items())), "",
             "| tool | schema tokens | turns offered | calls | families calling it | share of schema tokens |",
             "|---|---|---|---|---|---|"]
    tot = sum(offered[n] * schema_tok[n] for n in offered) or 1
    for n in sorted(offered, key=lambda n: -offered[n] * schema_tok[n]):
        lines.append(f"| {n} | {schema_tok[n]} | {offered[n]} | {called[n]} | {len(fams_called[n])} | "
                     f"{offered[n] * schema_tok[n] / tot:.1%} |")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--profiles", default="weak,mid,strong")
    a = ap.parse_args()
    print(main(a.seeds, a.profiles.split(",")))
