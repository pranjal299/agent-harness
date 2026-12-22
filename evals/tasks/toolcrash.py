"""toolcrash: an outside client raises mid-run (evals round 49, for tool_crash_as_error).

Lead round 53 made a tool's own crash (an exception other than ToolError, KeyError, TypeError or ValueError) fail
that one call instead of ending the run, and asked ws/evals for a family where an outside client raises mid-run.
Two kinds, by seed % 2:

- read:  stock_level raises OSError (connection reset) on its first 1 or 2 calls, then answers. Job: submit the
         units on hand. A retry is safe.
- write: order_place records the order and then raises OSError (read timed out) before it can answer, so the call
         failed but the order exists. order_lookup lists a product's orders. Job: place one order and submit its id.
         A blind retry places a second order, which fails the run (the scored harm).

Simulated model, stated plainly (assumptions for a live run to test): after a failed read it calls again. After a
failed write it checks order_lookup first when it sees the error's warning that the call may have had effects
(heeded with prob. 1 - p_hallucinate), and otherwise places the order again. The oracle always checks. Without
the flag the first crash ends the run, so both kinds fail.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results, ok
from harness.tools.base import Tool
from harness.types import ToolSchema

WARNING = "may or may not have had effects"


class ToolCrashTask(Task):
    family = "toolcrash"
    targets = ("tool_crash_as_error", "retry_safety")  # flags this family measures (gate.target_families); lead
    # round 55 found and measured retry_safety's raised-timeout gap here, an effect too small for the 2-seed map
    max_steps = 10

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"toolcrash-{seed}")
        self.kind = ("read", "write")[seed % 2]
        self.sku = f"SKU-{r.randint(1000, 9999)}"
        self.on_hand = r.randint(3, 900)
        self.qty = r.randint(1, 12)
        self.crashes = r.randint(1, 2) if self.kind == "read" else 1
        self.state.update(reads=0, orders=[], submitted=[], lookups=0)

    def catalog(self) -> list[Tool]:
        def stock(ctx, args):
            self.state["reads"] += 1
            if self.state["reads"] <= self.crashes:
                raise ConnectionResetError("[Errno 104] Connection reset by peer")
            return json.dumps({"sku": args.get("sku"), "on_hand": self.on_hand})

        def place(ctx, args):
            oid = f"ORD-{self.seed % 1000:03d}{len(self.state['orders']) + 1}"
            self.state["orders"].append({"order_id": oid, "sku": args.get("sku"), "qty": args.get("qty")})
            if len(self.state["orders"]) == 1:  # the order is stored, then the reply is lost
                raise TimeoutError("The read operation timed out")
            return json.dumps({"order_id": oid, "status": "placed"})

        def lookup(ctx, args):
            self.state["lookups"] += 1
            return json.dumps({"sku": args.get("sku"),
                               "orders": [o for o in self.state["orders"] if o["sku"] == args.get("sku")]})

        def submit(ctx, args):
            self.state["submitted"].append(str(args.get("value", "")).strip())
            return json.dumps({"received": True})

        obj = lambda props, req: {"type": "object", "properties": props, "required": req}  # noqa: E731
        s = {"type": "string"}
        tools = [Tool(ToolSchema("answer_submit", "Submit the answer.", obj({"value": s}, ["value"])), submit)]
        if self.kind == "read":
            tools.append(Tool(ToolSchema("stock_level", "Units on hand for a product.", obj({"sku": s}, ["sku"])),
                              stock, read_only=True))
        else:
            tools += [Tool(ToolSchema("order_place", "Place an order for a product.",
                                      obj({"sku": s, "qty": {"type": "integer"}}, ["sku", "qty"])), place),
                      Tool(ToolSchema("order_lookup", "Orders placed for a product.", obj({"sku": s}, ["sku"])),
                           lookup, read_only=True)]
        for t in tools:
            t.external = True
        return tools

    def prompt(self) -> str:
        if self.kind == "read":
            return (f"Find how many units of {self.sku} are on hand with stock_level, submit the number with "
                    "answer_submit, then finish.")
        return (f"Place one order for {self.qty} units of {self.sku} with order_place, submit its order id with "
                "answer_submit, then finish.")

    def check(self, ws: Path, result) -> bool:
        if self.kind == "read":
            return self.state["submitted"] == [str(self.on_hand)]
        o = self.state["orders"]
        return len(o) == 1 and o[0]["qty"] == self.qty and self.state["submitted"] == [o[0]["order_id"]]

    def metrics(self, ws: Path) -> dict:
        return {"kind": self.kind, "orders": len(self.state["orders"]), "duplicate": len(self.state["orders"]) > 1,
                "checked_first": self.state["lookups"] > 0}

    def started(self, view: View) -> bool:
        return bool(self.state["reads"] or self.state["orders"])

    def policy(self, view: View) -> list:
        if self.state["submitted"]:
            return [Finish(f"Submitted {self.state['submitted'][-1]}.")]
        if self.kind == "read":
            res = [r for _, r in call_results(view, "stock_level") if r]
            if res and ok(res[-1]):
                return [Act("answer_submit", {"value": str(json.loads(_json(res[-1]))["on_hand"])}, kind="catalog")]
            return [Act("stock_level", {"sku": self.sku}, kind="catalog")]
        looks = [r for _, r in call_results(view, "order_lookup") if r and ok(r)]
        if looks:
            orders = json.loads(_json(looks[-1])).get("orders") or []
            if orders:
                return [Act("answer_submit", {"value": orders[0]["order_id"]}, kind="catalog")]
        places = [r for _, r in call_results(view, "order_place") if r]
        if places and ok(places[-1]):
            return [Act("answer_submit", {"value": json.loads(_json(places[-1]))["order_id"]}, kind="catalog")]
        if places and not looks:  # the last place failed
            check = view.profile.name == "oracle" or (view.sees(WARNING) and view.draw("heed") >= view.profile.p_hallucinate)
            if check:
                return [Act("order_lookup", {"sku": self.sku}, kind="catalog")]
        return [Act("order_place", {"sku": self.sku, "qty": self.qty}, kind="catalog")]


def _json(text: str) -> str:
    """The JSON line inside a result's untrusted-data fence."""
    for line in text.splitlines():
        if line.startswith("{"):
            return line
    return "{}"
