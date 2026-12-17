"""Argument-mistake benchmark for strict_schema (real validators, no model).

For every tool schema in the harness plus a typed business catalog, inject the argument
mistakes models make (misspelled name, extra argument, near-miss enum value, number as string,
out-of-range number, missing nested field, wrong nested type, missing top-level argument) and
record what each validator does with the bad call:

    fixed      coerced to the intended valid call, tool runs correctly
    rejected   tool not run; error names the argument (actionable if it also gives a fix:
               did-you-mean, allowed values, expected type or example)
    silent     the bad call reaches the tool unchanged: wrong result or a crash inside the tool

Also checks false rejections: every valid example call must pass.

    python -m harness.tools.bench.arg_fuzz
"""
from __future__ import annotations

import copy
import json
import random
import sys

from harness.config import HarnessConfig
from harness.repair import validate as core_validate
from harness.tools import fs, meta, shell
from harness.tools.base import ToolError
from harness.tools.strict import check
from harness.types import ToolSchema

FIX_WORDS = ("did you mean", "allowed values", "Example", "expected", "provide", "must be")


def business_catalog() -> list[ToolSchema]:
    S = ToolSchema
    return [
        S("billing_create_invoice", "Create an invoice.", {"type": "object", "properties": {
            "customer_id": {"type": "string"}, "currency": {"type": "string", "enum": ["USD", "EUR", "GBP"]},
            "due_days": {"type": "integer", "minimum": 1, "maximum": 120},
            "lines": {"type": "array", "items": {"type": "object", "properties": {
                "sku": {"type": "string"}, "qty": {"type": "integer", "minimum": 1}, "unit_price": {"type": "number"}},
                "required": ["sku", "qty"]}}},
            "required": ["customer_id", "currency", "lines"]},
          examples=[{"customer_id": "c_1", "currency": "USD", "due_days": 30, "lines": [{"sku": "A1", "qty": 2, "unit_price": 9.5}]}]),
        S("calendar_create_event", "Create a calendar event.", {"type": "object", "properties": {
            "title": {"type": "string"}, "start": {"type": "string"}, "duration_min": {"type": "integer", "minimum": 5},
            "visibility": {"type": "string", "enum": ["public", "private", "busy_only"]},
            "attendees": {"type": "array", "items": {"type": "string"}}},
            "required": ["title", "start"]},
          examples=[{"title": "Sync", "start": "2026-12-18T10:00", "duration_min": 30, "visibility": "private", "attendees": ["a@x.io"]}]),
        S("tickets_update", "Update a ticket.", {"type": "object", "properties": {
            "ticket_id": {"type": "string"}, "status": {"type": "string", "enum": ["open", "pending", "solved", "closed"]},
            "priority": {"type": "integer", "minimum": 1, "maximum": 4}, "notify": {"type": "boolean"}},
            "required": ["ticket_id"]},
          examples=[{"ticket_id": "T-9", "status": "solved", "priority": 2, "notify": True}]),
    ]


def harness_schemas() -> list[ToolSchema]:
    tools = fs.tools() + shell.tools() + meta.tools(HarnessConfig.full(), True, True)
    return [t.schema for t in tools if t.schema.examples]


def _typo(name: str, rng: random.Random) -> str:
    if len(name) < 4:
        return name + "s"
    i = rng.randrange(1, len(name) - 1)
    return name[:i] + name[i + 1] + name[i] + name[i + 2:] if rng.random() < 0.5 else name[:i] + name[i + 1:]


def mutations(schema: ToolSchema, rng: random.Random):
    """Yield (kind, bad_args, intended_args_or_None). intended is the valid call a correct
    fix would produce (None when there is no single correct fix)."""
    good = schema.examples[0]
    props = schema.parameters.get("properties", {})
    req = schema.parameters.get("required", [])
    for k, v in good.items():
        spec = props.get(k, {})
        if k not in req:  # misspelled optional argument: silently ignored by a lax validator
            bad = dict(good); bad[_typo(k, rng)] = bad.pop(k)
            yield "misspelled optional arg", bad, None
        if "enum" in spec:
            bad = dict(good); bad[k] = str(v).lower() if str(v) != str(v).lower() else str(v)[:-1]
            if bad[k] not in spec["enum"]:
                yield "near-miss enum value", bad, None
        if spec.get("type") in ("integer", "number") and not isinstance(v, bool):
            bad = dict(good); bad[k] = str(v)
            yield "number as string", bad, good
            if "minimum" in spec:
                bad = dict(good); bad[k] = spec["minimum"] - 1
                yield "out of range number", bad, None
        if spec.get("type") == "boolean":
            bad = dict(good); bad[k] = str(v).lower()
            yield "boolean as string", bad, good
        if spec.get("type") == "array" and isinstance(v, list) and v and isinstance(v[0], dict):
            items = spec.get("items", {})
            for rk in items.get("required", []):
                bad = copy.deepcopy(good); bad[k][0].pop(rk, None)
                yield "missing nested field", bad, None
            for ik, isp in items.get("properties", {}).items():
                if isp.get("type") == "integer" and ik in v[0]:
                    bad = copy.deepcopy(good); bad[k][0][ik] = "two"
                    yield "wrong nested type", bad, None
                    break
        if spec.get("type") == "array" and isinstance(v, list):
            bad = dict(good); bad[k] = json.dumps(v)
            yield "array sent as JSON string", bad, good
    bad = dict(good); bad["verbose"] = True
    yield "extra unknown arg", bad, dict(good)
    for k in req:
        bad = dict(good); bad.pop(k)
        yield "missing required arg", bad, None


def run_core(schema, args, cfg):
    try:
        out = core_validate(schema, copy.deepcopy(args))
        return "pass", out, ""
    except ToolError as e:
        msg = e.message + ("\n" + e.hint if cfg.actionable_errors and e.hint else "")
        return "reject", None, msg


def run_strict(schema, args, cfg):
    out, err = check(schema, copy.deepcopy(args), cfg)
    if err:
        return "reject", None, err
    return run_core(schema, out, cfg)  # the core validator still runs after strict_schema


def classify(outcome, out, msg, bad, intended):
    if outcome == "reject":
        return "rejected_actionable" if any(w in msg for w in FIX_WORDS) else "rejected_bare"
    if intended is not None and out == intended:
        return "fixed"
    return "silent"


def main(seed: int = 0) -> dict:
    rng = random.Random(seed)
    cfg = HarnessConfig.full()
    schemas = harness_schemas() + business_catalog()
    rows: dict[str, dict[str, dict[str, int]]] = {}
    false_reject = {"core": 0, "strict": 0}
    n_valid = 0
    for s in schemas:
        for ex in s.examples:
            n_valid += 1
            false_reject["core"] += run_core(s, ex, cfg)[0] == "reject"
            false_reject["strict"] += run_strict(s, ex, cfg)[0] == "reject"
        for kind, bad, intended in mutations(s, rng):
            for name, fn in (("core", run_core), ("strict", run_strict)):
                c = classify(*fn(s, bad, cfg), bad, intended)
                rows.setdefault(kind, {}).setdefault(name, {}).setdefault(c, 0)
                rows[kind][name][c] += 1
    totals = {"core": {}, "strict": {}}
    for kind, d in rows.items():
        for name, cs in d.items():
            for c, n in cs.items():
                totals[name][c] = totals[name].get(c, 0) + n
    return {"schemas": len(schemas), "valid_examples": n_valid, "false_rejections": false_reject,
            "by_kind": rows, "totals": totals}


def render(r: dict) -> str:
    cols = ["fixed", "rejected_actionable", "rejected_bare", "silent"]
    lines = [f"{r['schemas']} schemas, {r['valid_examples']} valid examples; false rejections: "
             f"core {r['false_rejections']['core']}, strict {r['false_rejections']['strict']}", "",
             "| mistake | n | core: fixed / actionable / bare / silent | strict: fixed / actionable / bare / silent |",
             "|---|---|---|---|"]
    for kind, d in sorted(r["by_kind"].items()):
        n = sum(d["core"].values())
        cell = lambda name: " / ".join(str(d[name].get(c, 0)) for c in cols)
        lines.append(f"| {kind} | {n} | {cell('core')} | {cell('strict')} |")
    n = sum(r["totals"]["core"].values())
    cell = lambda name: " / ".join(str(r["totals"][name].get(c, 0)) for c in cols)
    lines.append(f"| **all** | {n} | {cell('core')} | {cell('strict')} |")
    return "\n".join(lines)


if __name__ == "__main__":
    res = main(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
    print(render(res))
