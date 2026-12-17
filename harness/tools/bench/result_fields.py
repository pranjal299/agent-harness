"""Bench for mcp_result_fields (tools round 46): a list tool whose items carry many fields the task ignores.

    PYTHONPATH=. python3 -m harness.tools.bench.result_fields

The tool is tests/fixtures/fake_mcp_fields.py: list_issues returns N issues with 14 fields each (body text,
URLs, author with avatar link, reactions, node id), as a GitHub-style API does. The task needs the number,
title, state and labels of each issue (for example "which open bugs mention checkout?").

Arms, all with HarnessConfig.full():
    no shaping        result_shaping off: the raw result goes to the model (up to the provider's limits)
    shaping           the default today: result_shaping keeps 25 items per list and applies the output cap
    result_fields     the call names items.number, items.title, items.state, items.labels

Counted: tokens the model reads for the result, and how many of the N issues it can see.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

from harness import Agent, HarnessConfig, tokens
from harness.models.scripted import ScriptedModel
from harness.tools.mcp import MCPClient
from harness.types import ToolCall

SERVER = str(Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fake_mcp_fields.py")
FIELDS = ["items.number", "items.title", "items.state", "items.labels"]


def run(n: int, arm: str) -> tuple[int, int]:
    ws = Path(tempfile.mkdtemp())
    c = MCPClient([sys.executable, SERVER], name="tracker", env={**os.environ, "FAKE_N": str(n)}).start()
    try:
        cfg = HarnessConfig.full()
        if arm == "no shaping":
            cfg = cfg.without("result_shaping")
        a = Agent(ScriptedModel([]), ws, cfg, catalog=c.as_tools())
        args = {"state": "all"}
        if arm == "result_fields":
            args["result_fields"] = FIELDS
        _, out, _ = a._execute_call(ToolCall("c", "tracker__list_issues", args))
        out = str(out)
        seen = {int(k) for k in re.findall(r"Issue (\d+):", out)}
        return tokens.count(out), len(seen)
    finally:
        c.close()
        shutil.rmtree(ws, ignore_errors=True)


def main() -> None:
    arms = ["no shaping", "shaping", "result_fields"]
    print(f"{'issues':>6s} " + " ".join(f"{a:>26s}" for a in arms))
    for n in (10, 40, 100):
        cells = []
        for arm in arms:
            tok, seen = run(n, arm)
            cells.append(f"{tok:>6d} tok, {seen:>3d}/{n} seen")
        print(f"{n:>6d} " + " ".join(f"{c:>26s}" for c in cells))


if __name__ == "__main__":
    main()
