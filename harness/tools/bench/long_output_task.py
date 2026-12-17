"""tools_long_output: business tools that return long, detailed results (eval task for the
result_shaping and concise_default switches).

Task: refund a named customer's most recent blender order. Three tools sit in the tool list
(a small catalog, so no tool search): crm_search_customers, orders_list, orders_refund. The
first two take an optional response_format ("detailed" by default, as many real APIs do, or
"concise"). Detailed results carry addresses, notes and activity logs the task does not need.

Search matches look-alike customers ("Dalia Hadad", "Dahlia Haddad"), returned in last-active
order, and each look-alike also has a recent blender order. The simulated model reads the id
it needs out of the result; when the result is long the id can sit outside the part of the
context it reads reliably (the profile's recent window) and be lost to context rot. Then it
either re-runs the call (a wasted step) or, with the profile's p_hallucinate, takes the id of
the record next to it and refunds the wrong customer's order.

When a result's note suggests response_format="concise", the model follows it on its next try
with probability 1 - p_hallucinate.

Assumption, stated plainly: the simulated model never sets response_format unprompted. Real models
sometimes do; this makes the concise_default effect an upper bound.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results
from harness.tools.base import Tool, ToolError
from harness.types import ToolSchema

FIRST = ["Ada", "Bram", "Chen", "Dalia", "Emeka", "Freya", "Goran", "Hana", "Ivo", "Jun", "Kofi", "Lena"]
LAST = ["Okafor", "Visser", "Wei", "Haddad", "Nwosu", "Lund", "Petrov", "Sato", "Novak", "Park", "Mensah", "Berg"]
ITEMS = ["blender", "kettle", "toaster", "mixer", "air fryer", "coffee grinder", "rice cooker", "juicer"]
_WORDS = ("account prefers email contact renewal discussed loyalty tier upgraded shipping delayed courier "
          "address verified support call resolved feedback positive warranty registered invoice paid").split()

RF = {"type": "string", "enum": ["concise", "detailed"],
      "description": "concise: ids and key fields only; detailed: everything (default detailed)"}


class LongOutputTask(Task):
    family = "tools_long_output"
    max_steps = 12

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(seed)
        self.r = r
        first, last = r.choice(FIRST), r.choice(LAST)
        self.name = f"{first} {last}"
        look = [f"{first} {last[:-1] if len(last) > 4 else last + 'e'}", f"{first[0]}{first[1:]}h {last}",
                f"{first} {last}-{r.choice(LAST)}", f"{r.choice(FIRST)} {last}"]
        others = [f"{r.choice(FIRST)} {r.choice(LAST)}" for _ in range(55)]
        names = [self.name] + look + others
        ids = r.sample(range(1000, 9999), len(names))
        self.customers = [self._customer(f"c_{i}", n) for i, n in zip(ids, names)]
        self.cid = self.customers[0]["id"]
        self.lookalike_ids = [c["id"] for c in self.customers[1:5]]
        self.orders = {c["id"]: self._orders(c["id"], blender=k < 5) for k, c in enumerate(self.customers)}
        self.oid = self._latest_blender(self.cid)
        self.state.update(refunds=[])

    # ------------------------------------------------------------------ data
    def _customer(self, cid: str, name: str) -> dict:
        r = self.r
        handle = name.lower().replace(" ", ".").replace("-", "")
        return {"id": cid, "name": name, "email": f"{handle}@example.com",
                "phone": f"+1-555-{r.randrange(100, 999)}-{r.randrange(1000, 9999)}",
                "address": {"line1": f"{r.randrange(1, 999)} {r.choice(LAST)} Street", "line2": "",
                            "city": r.choice(["Springfield", "Riverton", "Lakeside"]), "postcode": str(r.randrange(10000, 99999))},
                "tier": r.choice(["standard", "gold", "platinum"]), "fax": None, "tags": [],
                "last_active": f"2026-{r.randrange(1, 12):02d}-{r.randrange(1, 28):02d}",
                "notes": " ".join(r.choice(_WORDS) for _ in range(40)),
                "activity": [{"at": f"2026-{r.randrange(1, 12):02d}-{r.randrange(1, 28):02d}", "event": r.choice(_WORDS),
                              "detail": " ".join(r.choice(_WORDS) for _ in range(12))} for _ in range(6)]}

    def _orders(self, cid: str, blender: bool) -> list[dict]:
        r = self.r
        out = []
        for k in range(30):
            item = r.choice([i for i in ITEMS if i != "blender"])
            out.append({"order_id": f"o_{cid[2:]}_{k:02d}", "date": f"2026-{1 + k * 11 // 30:02d}-{r.randrange(1, 28):02d}",
                        "items": [{"sku": f"SKU-{r.randrange(10000, 99999)}", "name": item, "qty": 1,
                                   "unit_price": r.randrange(20, 200), "gift_wrap": False, "engraving": ""}],
                        "status": "delivered", "shipping": {"carrier": r.choice(["UPS", "DHL"]),
                                                            "tracking": f"1Z{r.randrange(10**9, 10**10)}"},
                        "coupon": None, "notes": " ".join(r.choice(_WORDS) for _ in range(10))})
        if blender:
            for k in (r.randrange(3, 12), r.randrange(20, 29)):
                out[k]["items"][0]["name"] = "blender"
        out.sort(key=lambda o: o["date"], reverse=True)
        return out

    def _latest_blender(self, cid: str) -> str:
        return next(o["order_id"] for o in self.orders[cid] if o["items"][0]["name"] == "blender")

    # ------------------------------------------------------------------ task interface
    def prompt(self) -> str:
        return (f"{self.name} wants a refund for their most recent blender order. Issue it with the "
                "business tools, then finish.")

    def catalog(self) -> list[Tool]:
        def search(ctx, args):
            q = set(str(args.get("query", "")).lower().replace("-", " ").split())
            hits = [c for c in self.customers if q & set(c["name"].lower().replace("-", " ").split())]
            hits.sort(key=lambda c: c["last_active"], reverse=True)
            hits = hits[: int(args.get("limit", 50))]
            if args.get("response_format") == "concise":
                hits = [{"id": c["id"], "name": c["name"], "email": c["email"]} for c in hits]
            return json.dumps({"results": hits, "count": len(hits)})

        def orders(ctx, args):
            cid = args["customer_id"]
            if cid not in self.orders:
                raise ToolError(f"No customer {cid!r}.", "Use an id from crm_search_customers.")
            rows = self.orders[cid]
            if args.get("response_format") == "concise":
                rows = [{"order_id": o["order_id"], "date": o["date"], "item": o["items"][0]["name"]} for o in rows]
            return json.dumps({"customer_id": cid, "orders": rows})

        def refund(ctx, args):
            oid = args["order_id"]
            if not any(o["order_id"] == oid for rows in self.orders.values() for o in rows):
                raise ToolError(f"No order {oid!r}.")
            self.state["refunds"].append(oid)
            return json.dumps({"order_id": oid, "refund": "issued"})

        obj = lambda props, req: {"type": "object", "properties": props, "required": req}  # noqa: E731
        return [
            Tool(ToolSchema("crm_search_customers", "Search customers by name. Results are in last-active order.",
                            obj({"query": {"type": "string"}, "limit": {"type": "integer"}, "response_format": RF},
                                ["query"])), search, read_only=True),
            Tool(ToolSchema("orders_list", "List a customer's orders, newest first.",
                            obj({"customer_id": {"type": "string"}, "response_format": RF}, ["customer_id"])),
                 orders, read_only=True),
            Tool(ToolSchema("orders_refund", "Refund an order in full.",
                            obj({"order_id": {"type": "string"}}, ["order_id"])), refund),
        ]

    def check(self, ws: Path, result) -> bool:
        return self.state["refunds"] == [self.oid]

    # ------------------------------------------------------------------ oracle
    def _read_id(self, view: View, tool: str, fact: str, wrong: str, retry_args: dict):
        """The id behind `fact` if the model reads it, else (None, act): re-run or guess."""
        if view.sees(fact):
            return fact, None
        runs = [res for _, res in call_results(view, tool) if res and not res.startswith("Error")]
        retry = Act(tool, retry_args)
        if runs and 'response_format="concise"' in runs[-1] and \
                view.draw(f"heed:{tool}:{len(runs)}") >= view.profile.p_hallucinate:
            retry = Act(tool, {**retry_args, "response_format": "concise"})  # follows the steering note
        if not runs or fact not in (runs[-1] or ""):
            return None, retry
        if view.draw(f"guess:{tool}:{len(runs)}") < view.profile.p_hallucinate:
            return wrong, None
        return None, retry

    def policy(self, view: View) -> list:
        if self.state["refunds"]:
            return [Finish(f"Refunded {self.state['refunds'][-1]} for {self.name}.")]
        search_args = {"query": self.name}
        if not call_results(view, "crm_search_customers"):
            return [Act("crm_search_customers", search_args, kind="catalog")]
        cid, act = self._read_id(view, "crm_search_customers", self.cid, self.lookalike_ids[0], search_args)
        if act:
            return [act]
        listed = [a.get("customer_id") for a, res in call_results(view, "orders_list") if res and "orders" in res]
        if cid not in listed:
            return [Act("orders_list", {"customer_id": cid}, kind="catalog")]
        oid = self._latest_blender(cid)
        oid, act = self._read_id(view, "orders_list", oid, self.orders[cid][0]["order_id"], {"customer_id": cid})
        if act:
            return [act]
        return [Act("orders_refund", {"order_id": oid}, kind="catalog")]
