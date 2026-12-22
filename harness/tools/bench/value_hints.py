"""Bench for empty_result_value_hints (tools round 119): empty results from a filter value spelled differently.

Simulated read-only services match filters exactly, as many real ones do. In each task the agent first makes an
unfiltered call (so some values have been seen), then a filtered one.

  near miss     the filter value names a real value in another spelling ("In Progress" for in_progress); the
                right answer is not empty
  truly empty   the filter value is spelled right and no record has it; the right answer is "none"
  unseen        the value is right but no earlier result showed it, and records exist (should not be hinted at)

A simulated agent reports "none" on an empty result, unless the harness names a spelling the data uses, in which
case it retries once with that spelling. Counted: wrong answers, and hints on results that were right to be empty
(a near-spelling hint there would mislead; a list of values seen so far is counted apart as noise).
The held-out set (other services, fields and spellings) was written before the first run and run once.

    PYTHONPATH=. python3 -m harness.tools.bench.value_hints
"""
from __future__ import annotations

import json
import shutil
import tempfile

ORDERS = [{"id": f"o{i}", "status": s, "priority": p, "region": r}
          for i, (s, p, r) in enumerate([("shipped", "high", "us-east"), ("in_progress", "low", "eu-west"),
                                         ("on_hold", "medium", "us-east"), ("shipped", "low", "ap-south"),
                                         ("cancelled", "high", "eu-west")])]
TICKETS = [{"key": f"T-{i}", "state": s, "team": t, "type": ty}
           for i, (s, t, ty) in enumerate([("Open", "Platform", "Bug"), ("Resolved", "Billing", "Task"),
                                           ("Waiting for customer", "Platform", "Bug"), ("Open", "Data Eng", "Story")])]

# (service records, tool name, list call args shown first (records limited to these), filter args, kind, answer ids)
DEV = [
    (ORDERS, "shop__search_orders", {}, {"status": "In Progress"}, "near"),
    (ORDERS, "shop__search_orders", {}, {"status": "on-hold"}, "near"),
    (ORDERS, "shop__search_orders", {}, {"status": "Shipped"}, "near"),
    (ORDERS, "shop__search_orders", {}, {"region": "US East"}, "near"),
    (ORDERS, "shop__search_orders", {}, {"status": "refunded"}, "empty"),
    (ORDERS, "shop__search_orders", {}, {"priority": "urgent"}, "empty"),
    (ORDERS, "shop__search_orders", {"region": "us-east"}, {"status": "cancelled"}, "unseen"),
]
HELD_OUT = [
    (TICKETS, "desk__find_tickets", {}, {"state": "open"}, "near"),
    (TICKETS, "desk__find_tickets", {}, {"team": "data-eng"}, "near"),
    (TICKETS, "desk__find_tickets", {}, {"state": "waiting_for_customer"}, "near"),
    (TICKETS, "desk__find_tickets", {}, {"type": "bugs"}, "near"),
    (TICKETS, "desk__find_tickets", {}, {"team": "Security"}, "empty"),
    (TICKETS, "desk__find_tickets", {}, {"state": "Closed"}, "empty"),
    (TICKETS, "desk__find_tickets", {"team": "Platform"}, {"state": "Resolved"}, "unseen"),
    (TICKETS, "desk__find_tickets", {}, {"type": "Epic"}, "empty"),
]


def _task(records, name, first, filt, kind, on: bool) -> dict:
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    from ...types import ToolCall, ToolSchema
    from ..base import Tool

    def search(ctx, args):
        rows = [r for r in records if all(r.get(k) == v for k, v in args.items())]
        return json.dumps({"results": rows, "count": len(rows)})
    fields = sorted({k for r in records for k in r})
    t = Tool(ToolSchema(name, "Search records by exact field values.",
                        {"type": "object", "properties": {f: {"type": "string"} for f in fields}}), search,
             read_only=True)
    t.external = True
    cfg = HarnessConfig.full() if on else HarnessConfig.full().without("empty_result_value_hints")
    ws = tempfile.mkdtemp()
    try:
        a = Agent(ScriptedModel([]), ws, cfg, catalog=[t])
        for m in a.middleware:
            m.on_start(a)
        a._execute_call(ToolCall("l", name, dict(first)))
        _, out, _ = a._execute_call(ToolCall("f", name, dict(filt)))
        out = str(out)
        near_hint = "is spelled" in out
        list_hint = "returned so far" in out
        if near_hint:
            spelled = out.split('is spelled "', 1)[1].split('"', 1)[0]
            key = next(iter(filt))
            _, out, _ = a._execute_call(ToolCall("r", name, {key: spelled}))
            out = str(out)
        got_none = '"count": 0' in out or "came back empty" in out or out.strip().endswith("{}\n</untrusted-data>") \
            or "{}" in out.split("</untrusted-data>")[0][-6:]
        truth_none = kind == "empty"
        return {"wrong": got_none != truth_none, "near_hint": near_hint, "list_hint": list_hint}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def run(tasks, on: bool) -> dict:
    res = {"n": len(tasks), "wrong": 0, "misleading": 0, "noise": 0, "by_kind": {}}
    for records, name, first, filt, kind in tasks:
        r = _task(records, name, first, filt, kind, on)
        res["wrong"] += r["wrong"]
        k = res["by_kind"].setdefault(kind, [0, 0])
        k[0] += 1
        k[1] += r["wrong"]
        if kind in ("empty", "unseen") and r["near_hint"]:
            res["misleading"] += 1
        if kind in ("empty", "unseen") and r["list_hint"]:
            res["noise"] += 1
    return res


def main() -> None:
    for label, tasks in (("dev", DEV), ("held-out (run once)", HELD_OUT)):
        off, on = run(tasks, False), run(tasks, True)
        kinds = ", ".join(f"{k} {on['by_kind'][k][0]}: {off['by_kind'][k][1]} -> {on['by_kind'][k][1]} wrong"
                          for k in off["by_kind"])
        print(f"{label}, {off['n']} tasks: wrong answers {off['wrong']} -> {on['wrong']} ({kinds}); misleading "
              f"spelling hints {on['misleading']}; value lists on results that were right to be empty {on['noise']}")


if __name__ == "__main__":
    main()
