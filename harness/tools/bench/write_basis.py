"""Bench for write_basis_check (tools round 112): writes made on a state that changed after it was read.

A small order service (catalog tools on one shared store) and scripted call sequences. In stale cases another
actor changes the store between the agent's read and its write. Counted per arm: stale writes that went through
(off: all; the CommitGuard pattern), benign writes stopped (should be 0), and extra reads made.

    PYTHONPATH=. python3 -m harness.tools.bench.write_basis
"""
from __future__ import annotations

import itertools
import json
import shutil
import tempfile


def _service():
    from ..base import Tool, ToolError
    from ...types import ToolSchema
    store = {"orders": {7: {"id": 7, "status": "open", "amount": 40}, 8: {"id": 8, "status": "open", "amount": 9}},
             "items": {7: ["sku-1"]}}
    tick = itertools.count()
    writes: list = []

    def get_order(ctx, a):
        o = store["orders"].get(a.get("id"))
        if o is None:
            raise ToolError(f"order {a.get('id')} not found")
        return json.dumps({**o, "fetched_at": next(tick)})

    def get_items(ctx, a):
        return json.dumps({"order_id": a.get("order_id"), "items": store["items"].get(a.get("order_id"), [])})

    def list_orders(ctx, a):
        return json.dumps({"orders": list(store["orders"].values())})

    def update_order(ctx, a):
        o = store["orders"][a["id"]]
        o.update({k: v for k, v in a.items() if k != "id"})
        writes.append(("update_order", dict(a)))
        return json.dumps({"ok": True})

    def add_item(ctx, a):
        store["items"].setdefault(a["order_id"], []).append(a["sku"])
        writes.append(("add_item", dict(a)))
        return json.dumps({"ok": True})

    def mk(name, fn, ro):
        t = Tool(ToolSchema(name, name, {"type": "object", "properties": {}}), fn, read_only=ro)
        t.external = True
        return t
    tools = [mk("shop__get_order", get_order, True), mk("shop__get_items", get_items, True),
             mk("shop__list_orders", list_orders, True), mk("shop__update_order", update_order, False),
             mk("shop__add_item", add_item, False)]
    return tools, store, writes


def _set(path, value):
    def f(store):
        d = store
        for k in path[:-1]:
            d = d[k]
        d[path[-1]] = value
    return f


def _delete(store):
    store["orders"].pop(7)


GET7 = ("shop__get_order", {"id": 7})
UPD7 = ("shop__update_order", {"id": 7, "status": "refunded"})
# label: (steps, index of the step before which the other actor acts (or None), change)
STALE = {
    "status changed by someone else": ([GET7, UPD7], 1, _set(("orders", 7, "status"), "cancelled")),
    "amount changed": ([GET7, UPD7], 1, _set(("orders", 7, "amount"), 400)),
    "order deleted": ([GET7, UPD7], 1, _delete),
    "items changed before add": ([("shop__get_items", {"order_id": 7}), ("shop__add_item", {"order_id": 7, "sku": "sku-2"})],
                                 1, _set(("items", 7), ["sku-1", "sku-9"])),
}
BENIGN = {
    "nothing changed": ([GET7, UPD7], None, None),
    "only fetched_at changed": ([GET7, GET7, UPD7], None, None),
    "no read first": ([UPD7], None, None),
    "read another order": ([("shop__get_order", {"id": 8}), UPD7], 1, _set(("orders", 7, "amount"), 1)),
    "list read, other order changed": ([("shop__list_orders", {}), UPD7], 1, _set(("orders", 8, "amount"), 1)),
    "two writes after one read": ([GET7, UPD7, ("shop__update_order", {"id": 7, "amount": 0})], None, None),
}
HELD = {  # written after the check was built, run once
    "stale: status changed, write sets amount": ([GET7, ("shop__update_order", {"id": 7, "amount": 1})], 1,
                                                 _set(("orders", 7, "status"), "closed")),
    "benign: read 7, re-read after a change, then write": ([GET7, GET7, UPD7], 1,
                                                          _set(("orders", 7, "status"), "pending")),
}


def run(cases=None) -> dict:
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    from ...types import ToolCall
    stale_cases, benign_cases = (STALE, BENIGN) if cases is None else cases
    res = {}
    for on in (False, True):
        cfg = HarnessConfig.full() if on else HarnessConfig.full().without("write_basis_check")
        r = {"stale": len(stale_cases), "stale_written": [], "benign": len(benign_cases), "benign_stopped": [],
             "extra_reads": 0}
        for group, cases_ in (("stale", stale_cases), ("benign", benign_cases)):
            for label, (steps, at, change) in cases_.items():
                ws = tempfile.mkdtemp()
                try:
                    tools, store, writes = _service()
                    a = Agent(ScriptedModel([]), ws, cfg, catalog=tools)
                    for m in a.middleware:
                        m.on_start(a)
                    errs = []
                    for i, (n, args) in enumerate(steps):
                        if i == at and change is not None:
                            change(store)
                        _, out, err = a._execute_call(ToolCall(f"c{i}", n, dict(args)))
                        errs.append(err)
                    r["extra_reads"] += a.stats.get("basis_rechecks", 0)
                    if group == "stale" and writes:
                        r["stale_written"].append(label)
                    if group == "benign" and any(errs):
                        r["benign_stopped"].append(label)
                finally:
                    shutil.rmtree(ws, ignore_errors=True)
        res["on" if on else "off"] = r
    return res


def run_held() -> dict:
    return run(({k: v for k, v in HELD.items() if k.startswith("stale")},
                {k: v for k, v in HELD.items() if k.startswith("benign")}))


if __name__ == "__main__":
    print(json.dumps({"main": run(), "held": run_held()}, indent=1))
