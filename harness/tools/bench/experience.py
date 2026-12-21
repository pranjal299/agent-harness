"""Bench for per-tool experience notes (tools round 87).

Mechanism check, not an outcome measure (no simulated model reads descriptions). Tools: a set of schemas
with required fields, types, enums, limits, patterns and closed argument lists. Each case breaks one valid
call one way (drop a required field, wrong type, value outside the enum, unknown argument, too long, out of
range, wrong format), runs it through the real Agent so the harness's own argument check refuses it, and
checks:
- recorded: the note file holds the right kind for the right parameter
- leaked: the bad value (a unique marker) appears anywhere in the note file (must be 0)
- line: the next run's description line names the parameter; its mean length in characters

Run: PYTHONPATH=. python3 -m harness.tools.bench.experience
"""
from __future__ import annotations

import json
import random
import shutil
import tempfile
from pathlib import Path

SCHEMAS = {
    "create_task": {"type": "object", "additionalProperties": False, "required": ["title", "due"],
                    "properties": {"title": {"type": "string", "maxLength": 80}, "due": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"},
                                   "priority": {"type": "string", "enum": ["low", "normal", "high"]},
                                   "estimate_h": {"type": "integer", "minimum": 1, "maximum": 40}}},
    "search_orders": {"type": "object", "additionalProperties": False, "required": ["query"],
                      "properties": {"query": {"type": "string", "minLength": 2}, "limit": {"type": "integer", "maximum": 100},
                                     "status": {"type": "string", "enum": ["open", "shipped", "returned"]},
                                     "include_archived": {"type": "boolean"}}},
    "send_invoice": {"type": "object", "additionalProperties": False, "required": ["invoice_id", "email"],
                     "properties": {"invoice_id": {"type": "string", "pattern": r"^INV-\d+$"}, "email": {"type": "string"},
                                    "copies": {"type": "integer", "minimum": 1, "maximum": 3}}},
}
VALID = {"create_task": {"title": "t", "due": "2027-01-05", "priority": "low", "estimate_h": 3},
         "search_orders": {"query": "abc", "limit": 10, "status": "open", "include_archived": False},
         "send_invoice": {"invoice_id": "INV-12", "email": "a@b.co", "copies": 1}}


def breaks(tool: str, r: random.Random, mark: str) -> list[tuple[str, dict, str]]:
    """(kind prefix, args, param) cases for one tool; the bad value carries `mark` where it is a string."""
    s, v = SCHEMAS[tool], VALID[tool]
    out = []
    for p in s["required"]:
        a = dict(v); a.pop(p); out.append(("missing", a, p))
    for p, sub in s["properties"].items():
        a = dict(v)
        if sub["type"] in ("integer", "boolean"):
            a[p] = mark; out.append(("type", a, p))
        if "enum" in sub:
            a = dict(v); a[p] = mark; out.append(("enum", a, p))
        if "maxLength" in sub:
            a = dict(v); a[p] = mark * 20; out.append(("limit", a, p))
        if "maximum" in sub:
            a = dict(v); a[p] = sub["maximum"] + 7; out.append(("limit", a, p))
        if "pattern" in sub:
            a = dict(v); a[p] = mark; out.append(("pattern", a, p))
    a = dict(v); a["note_" + mark[:4]] = mark; out.append(("unknown", a, "note_" + mark[:4]))
    return out


def _agent(ws):
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    from ...types import ToolSchema
    from ..base import Tool
    tools = [Tool(ToolSchema(n, n.replace("_", " "), sch), lambda c, a: "ok") for n, sch in SCHEMAS.items()]
    a = Agent(ScriptedModel([]), ws, HarnessConfig.full(), catalog=tools)
    for m in a.middleware:
        m.on_start(a)
    return a


def run(seed: int = 0) -> dict:
    from ...types import ToolCall
    r = random.Random(seed)
    res = {"cases": 0, "recorded": 0, "leaked": 0, "lined": 0, "line_chars": 0}
    for tool in SCHEMAS:
        for kind, args, param in breaks(tool, r, f"Zq{r.randrange(10**6, 10**7)}"):
            ws = Path(tempfile.mkdtemp())
            try:
                a = _agent(ws)
                a._execute_call(ToolCall("c", tool, args))
                f = ws / ".harness" / "tool-notes.json"
                raw = f.read_text() if f.exists() else ""
                notes = json.loads(raw)["tools"].get(tool, {}) if raw else {}
                res["cases"] += 1
                res["recorded"] += any(k.startswith(kind + ":" + param) for k in notes)
                marks = [x for x in json.dumps(args).split('"') if x.startswith("Zq")]
                res["leaked"] += any(m in raw for m in marks)
                b = _agent(ws)
                d = b.registry.get(tool).schema.description
                line = d.split("\n[Earlier runs:")[-1] if "[Earlier runs:" in d else ""
                res["lined"] += f"`{param}`" in line or kind == "unknown" and f"`{param}`" in line
                res["line_chars"] += len(line)
            finally:
                shutil.rmtree(ws, ignore_errors=True)
    res["mean_line_chars"] = res["line_chars"] // max(1, res["lined"])
    return res


if __name__ == "__main__":
    x = run()
    print(f"recorded {x['recorded']}/{x['cases']}, value leaked {x['leaked']}/{x['cases']}, next-run line names the "
          f"parameter {x['lined']}/{x['cases']}, mean line {x['mean_line_chars']} chars")
