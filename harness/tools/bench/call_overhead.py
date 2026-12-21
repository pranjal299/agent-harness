"""Per-call harness overhead by catalog size (tools round 88).

Times `_execute_call` on one read-only catalog tool with HarnessConfig.full(), for catalogs of 5 to 2,000
tools (the catalog eval's tools, padded with more of the same shape), with the registry-version guard on and
with it disabled (every wrapper walks the whole registry on every call, as before round 88). Read-only, so
the effect ledger's two fsyncs per call are not in the numbers.

Run: PYTHONPATH=. python3 -m harness.tools.bench.call_overhead
"""
from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path


def _tools(n: int):
    from ...types import ToolSchema
    from ..base import Tool
    from evals.tasks.catalog import CatalogTask
    base = CatalogTask(0).catalog()
    out = list(base[:n])
    i = 0
    while len(out) < n:
        out.append(Tool(ToolSchema(f"pad_get_item_{i}", f"Get item {i}.", {"type": "object", "properties": {"id": {"type": "string"}}}),
                        lambda c, a: "ok", read_only=True))
        i += 1
    return out


def measure(n: int, guard: bool, calls: int = 300) -> float:
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    from ...types import ToolCall
    from .. import base as B
    saved = B.registry_unchanged
    if not guard:
        B.registry_unchanged = lambda owner, reg: False
        import sys
        for mod in list(sys.modules.values()):
            if getattr(mod, "registry_unchanged", None) is saved and mod is not B:
                mod.registry_unchanged = B.registry_unchanged
    ws = Path(tempfile.mkdtemp())
    try:
        tools = _tools(n)
        a = Agent(ScriptedModel([]), ws, HarnessConfig.full(), catalog=tools)
        for m in a.middleware:
            m.on_start(a)
        t = next(x for x in tools if x.read_only and x.schema.examples)
        a.ctx.loaded_tools.add(t.name)
        ex = t.schema.examples[0]
        for i in range(20):
            a._execute_call(ToolCall(f"w{i}", t.name, dict(ex)))
        s = time.perf_counter()
        for i in range(calls):
            a._execute_call(ToolCall(f"c{i}", t.name, dict(ex)))
        return (time.perf_counter() - s) / calls * 1e3
    finally:
        shutil.rmtree(ws, ignore_errors=True)
        if not guard:
            import sys
            for mod in list(sys.modules.values()):
                if getattr(mod, "registry_unchanged", None) is B.registry_unchanged and mod is not B:
                    mod.registry_unchanged = saved
            B.registry_unchanged = saved


def run(sizes=(5, 150, 500, 2000)) -> dict:
    return {n: {"before": round(measure(n, False), 3), "after": round(measure(n, True), 3)} for n in sizes}


if __name__ == "__main__":
    for n, v in run().items():
        print(f"{n:5d} tools: {v['before']:.3f} ms/call before, {v['after']:.3f} ms/call after")
