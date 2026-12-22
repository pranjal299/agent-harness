"""Bench for result_fit_structure (tools round 110): over-cap JSON results, cut by position or by structure.

After the delivery-aware logging study in the ideas log (arXiv 2610.36114): a fixed-length cut of JSON tool
results broke about a third of them at low context use, and one list was delivered 4.7% vs 99.3% for another,
because a position cut drops whatever comes later. Each case is a catalog tool returning one large JSON result
(over the 2,000-token cap after the usual 25-item list trim) and names the value a task would need from it.
Counted per arm: results that still parse as JSON, needed values delivered, top-level fields delivered.
result_tables is off here so "parses as JSON" can be checked directly; it is checked with tables on too.

    PYTHONPATH=. python3 -m harness.tools.bench.structural_fit
"""
from __future__ import annotations

import json
import re
import shutil
import tempfile


def _rec(i, text=40):
    return {"id": f"o-{i}", "status": "open", "note": "x" * text}


CASES = {  # label: (result, needed value as text)
    "second list after a long first one": ({"orders": [_rec(i, 300) for i in range(80)],
                                            "refunds": [{"id": f"rf-{i}", "amount": i} for i in range(10)]}, "rf-0"),
    "paging cursor after the list": ({"results": [_rec(i, 400) for i in range(60)], "next_cursor": "c-77"}, "c-77"),
    "long description before the items": ({"description": "lorem ipsum " * 2000,
                                           "items": [{"sku": f"sku-{i}"} for i in range(5)]}, "sku-0"),
    "summary after nested lists": ({"data": {"users": [_rec(i, 200) for i in range(50)],
                                             "groups": [_rec(i, 200) for i in range(30)]},
                                    "summary": {"total_users": 50}}, "total_users"),
    "records with long text fields": ({"tickets": [{"id": f"t-{i}", "body": "word " * 600} for i in range(12)]},
                                      "t-11"),
    "error field at the end": ({"rows": [_rec(i, 500) for i in range(40)], "warning": "results are stale"},
                               "results are stale"),
}
HELD = {  # written after the fit was built, run once
    "two lists, needed one second": ({"a": [_rec(i, 600) for i in range(40)], "b": [{"k": "needle-b"}]}, "needle-b"),
    "status after a blob": ({"blob": "z" * 30000, "status": "complete"}, "complete"),
    "top-level list with a trailing total": ([_rec(i, 800) for i in range(30)] + [{"total": 30}], '"total"'),
    "deep object last": ({"items": [_rec(i, 300) for i in range(60)], "meta": {"page": {"next": "p-2"}}}, "p-2"),
}


def _tool(result):
    from harness.tools.base import Tool
    from harness.types import ToolSchema
    return Tool(ToolSchema("fetch_report", "Get the report.", {"type": "object", "properties": {}}),
                lambda ctx, args: json.dumps(result), read_only=True)


def _body(out: str) -> str:
    s = re.sub(r"^<untrusted-data[^>]*>\n|\n</untrusted-data>$", "", out.strip())
    return re.split(r"\n\[", s, maxsplit=1)[0]


def run(cases=None, tables=False) -> dict:
    from harness import Agent, HarnessConfig
    from harness.models.scripted import ScriptedModel
    from harness.types import ToolCall
    cases = CASES if cases is None else cases
    res = {}
    for on in (False, True):
        cfg = HarnessConfig.full() if on else HarnessConfig.full().without("result_fit_structure")
        if not tables:
            cfg = cfg.without("result_tables")
        r = {"cases": len(cases), "parses": 0, "needed_delivered": 0, "fields": 0, "fields_delivered": 0,
             "missed": []}
        for label, (result, needed) in cases.items():
            ws = tempfile.mkdtemp()
            try:
                a = Agent(ScriptedModel([]), ws, cfg, catalog=[_tool(result)])
                _, out, _ = a._execute_call(ToolCall("c", "fetch_report", {}))
                out = str(out)
                body = _body(out)
                try:
                    got = json.loads(body)
                    r["parses"] += 1
                except ValueError:
                    got = None
                if needed in out:
                    r["needed_delivered"] += 1
                else:
                    r["missed"].append(label)
                if isinstance(result, dict):
                    r["fields"] += len(result)
                    r["fields_delivered"] += sum(f'"{k}"' in out for k in result)
            finally:
                shutil.rmtree(ws, ignore_errors=True)
        res["on" if on else "off"] = r
    return res


if __name__ == "__main__":
    print(json.dumps({"main": run(), "held": run(HELD), "main_tables_on": run(tables=True)}, indent=1))
