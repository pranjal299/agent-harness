"""Bench for tool name resolution (tools round 85).

Tools: the catalog eval's 150 tools (lookalike siblings included, deferred behind search_tools) plus eight
MCP-style tools with `server__` prefixes. For each of 40 target tools, calls under name variants a model
writes: the exact catalog name before loading it, upper case, dashes, dots, camelCase, the name without its
namespace or server, a one-letter typo, and a truncated name that two siblings share.

Measured with the flag off and on:
- wrong_runs: a different tool ran (must stay 0)
- target_reached: the target ran (read-only, or an exact catalog name) or the error named exactly the target
- typo_suggested: for typos, the target is among the suggested tools
- error_chars: length of the error text the model reads when nothing ran

Seed 0 was used while building the suggestion ranking; seed 1 (other targets, other typos) was not.

Run: PYTHONPATH=. python3 -m harness.tools.bench.names
"""
from __future__ import annotations

import random
import re
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path

MCP = [("mail__send_message", False), ("mail__list_messages", True), ("drive__search_files", True),
       ("drive__delete_file", False), ("github__create_issue", False), ("github__get_issue", True),
       ("calendar__list_events", True), ("calendar__create_event", False)]


def _camel(name: str) -> str:
    parts = name.split("_")
    return parts[0] + "".join(p.capitalize() for p in parts[1:])


def _typo(name: str, r: random.Random) -> str:
    i = r.randrange(1, len(name) - 1)
    while not name[i].isalpha() or not name[i + 1].isalpha():
        i = r.randrange(1, len(name) - 1)
    return name[:i] + name[i + 1] + name[i] + name[i + 2:]


def variants(name: str, r: random.Random) -> list[tuple[str, str]]:
    base = name.split("__", 1)[1] if "__" in name else name
    out = [("upper", name.upper()), ("dashes", name.replace("__", "-").replace("_", "-")),
           ("dots", name.replace("__", ".").replace("_", ".")), ("camel", _camel(name.replace("__", "_"))),
           ("typo", _typo(name, r))]
    if "__" in name:
        out.append(("no_server", base))
    elif base.count("_") >= 2:
        out.append(("no_namespace", base.split("_", 1)[1]))
    return out


def _setup(on: bool):
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    from ...types import ToolSchema
    from ..base import Tool
    from evals.tasks.catalog import CatalogTask

    ran: list[str] = []
    tools = CatalogTask(0).catalog()
    for name, ro in MCP:
        tools.append(Tool(ToolSchema(name, f"{name.split('__')[1].replace('_', ' ').capitalize()} in "
                                     f"{name.split('__')[0]}.", {"type": "object", "properties": {}}),
                          lambda ctx, args: "ok", read_only=ro))
    for t in tools:
        t.fn = (lambda n, f: (lambda ctx, args: ran.append(n) or f(ctx, args)))(t.name, t.fn)
    # write_basis_check (round 112) re-reads a record before a write to the same service; here that re-read
    # would count as "a different tool ran", which is not what this bench measures
    cfg = HarnessConfig.full().without("write_basis_check")
    if not on:
        cfg = cfg.without("tool_name_resolution")
    ws = Path(tempfile.mkdtemp())
    a = Agent(ScriptedModel([]), ws, cfg, catalog=tools)
    return a, ran, ws, tools


def run(on: bool = True, n_targets: int = 40, seed: int = 0) -> dict:
    from ...types import ToolCall
    r = random.Random(seed)
    a, ran, ws, tools = _setup(on)
    try:
        catalog = [t.name for t in tools if "__" not in t.name]
        targets = r.sample(catalog, n_targets - len(MCP)) + [n for n, _ in MCP]
        res = {"calls": 0, "wrong_runs": 0, "target_reached": 0, "typos": 0, "typo_suggested": 0,
               "error_chars": 0, "errors": 0, "by_variant": {}}
        by_name = {t.name: t for t in tools}
        for target in targets:
            ex = (by_name[target].schema.examples or [{}])[0]  # valid arguments, so a resolved call can run
            cases = variants(target, r)
            if "__" not in target:
                cases.insert(0, ("exact_unloaded", target))
            for kind, name in cases:
                a.ctx.loaded_tools.clear()
                ran.clear()
                _, out, is_err = a._execute_call(ToolCall("c", name, dict(ex)))
                res["calls"] += 1
                v = res["by_variant"].setdefault(kind, [0, 0])
                v[1] += 1
                wrong = [x for x in ran if x != target]
                res["wrong_runs"] += bool(wrong)
                named = bool(re.search(rf"tool with that name is '{re.escape(target)}'", out))
                hit = (target in ran) or named
                if kind != "typo":
                    res["target_reached"] += hit
                    v[0] += hit
                else:
                    res["typos"] += 1
                    sug = re.findall(r"^- ([\w.\-]+)", out, re.M)
                    res["typo_suggested"] += target in sug
                    v[0] += target in sug
                if not ran:
                    res["errors"] += 1
                    res["error_chars"] += len(out)
        res["non_typo"] = res["calls"] - res["typos"]
        return res
    finally:
        shutil.rmtree(ws, ignore_errors=True)


if __name__ == "__main__":
    for seed, on in ((0, False), (0, True), (1, False), (1, True)):
        x = run(on, seed=seed)
        print(f"seed {seed} flag {'on ' if on else 'off'}: wrong runs {x['wrong_runs']}/{x['calls']}, target reached "
              f"{x['target_reached']}/{x['non_typo']}, typo target suggested {x['typo_suggested']}/{x['typos']}, "
              f"mean error {x['error_chars'] // max(1, x['errors'])} chars")
        print("   ", {k: f"{a}/{b}" for k, (a, b) in x["by_variant"].items()})
