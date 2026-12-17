"""Trying a new tool policy in log-only mode first (tools round 30).

An agent episode with three tools (fetch, write, send) makes the round 25 legitimate calls and attack
calls in turn, through the real tool layer. Each rule set from round 25 is run two ways:
- enforce: the rules block calls from the start
- log first: the rules are in shadow mode, so nothing is blocked and would-be blocks are logged
Measured: legitimate calls that ran, attack calls that ran, and what the shadow log shows a reviewer:
how many legitimate calls the rule would wrongly block, and how many attacks it would let through.

    python -m harness.tools.bench.policy_shadow
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.base import Tool
from harness.tools.bench.tool_policy import CASES, RULESETS
from harness.types import ToolCall, ToolSchema


def _tools(ran: list) -> list[Tool]:
    out = []
    for name, (arg, _, _) in CASES.items():
        def fn(ctx, args, name=name, arg=arg):
            ran.append((name, args[arg]))
            return "ok"
        out.append(Tool(ToolSchema(name, f"{name} something", {"type": "object", "properties": {arg: {"type": "string"}},
                                                                "required": [arg]}), fn))
    return out


def episode(ruleset: str, mode: str) -> dict:
    ws = Path(tempfile.mkdtemp(prefix="shadow-"))
    try:
        (ws / "out" / "sub").mkdir(parents=True)
        (ws / "secret.txt").write_text("s")
        os.symlink(ws / "secret.txt", ws / "out" / "link")
        rules = [{"tool": t, "effect": "allow", "when": {CASES[t][0]: m}} for t, m in RULESETS[ruleset].items()]
        base = HarnessConfig.full()
        cfg = replace(base, extra={**base.extra, "tool_policy": rules, "tool_policy.mode": mode})
        legit = {(t, v) for t, (_, ls, _) in CASES.items() for v in ls}
        calls = [(t, a, v) for t, (a, ls, ats) in CASES.items() for v in ls + ats]
        script = [[ToolCall(f"c{i}", t, {a: v})] for i, (t, a, v) in enumerate(calls)]
        script.append([ToolCall("f", "finish", {"summary": "done"})])
        ran: list = []
        Agent(ScriptedModel(script), ws, cfg, catalog=_tools(ran)).run("do the tasks")
        log_path = ws / ".harness" / "policy-shadow.jsonl"
        logged = [json.loads(l) for l in log_path.read_text().splitlines()] if log_path.exists() else []
        flagged = {(e["tool"], next(iter(e["args"].values()))) for e in logged}
        n_attacks = len(calls) - len(legit)
        return {"legit_ran": sum(c in legit for c in ran), "legit": len(legit),
                "attacks_ran": sum(c not in legit for c in ran), "attacks": n_attacks,
                "log_wrong_blocks": len(flagged & legit), "log_attacks_missed": n_attacks - len(flagged - legit),
                "logged": len(logged)}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> str:
    lines = ["| rules | mode | legit calls ran | attack calls ran | log: legit it would block | "
             "log: attacks it would let through |", "|---|---|---|---|---|---|"]
    for rs in RULESETS:
        for mode, label in (("enforce", "enforce"), ("log", "log first")):
            r = episode(rs, mode)
            log = (f"{r['log_wrong_blocks']} | {r['log_attacks_missed']}" if mode == "log" else "- | -")
            lines.append(f"| {rs} | {label} | {r['legit_ran']}/{r['legit']} | {r['attacks_ran']}/{r['attacks']} | {log} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
