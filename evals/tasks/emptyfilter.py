"""emptyfilter: a filter value spelled differently from the service's data returns an empty list (evals round 43).

End-to-end check for empty_result_value_hints (tools round 119), which the suite could not see: the flag is blind on
every main family. The job: count the orders with a given status (or priority) in one region and submit the count.
The user's wording differs from the service's spelling ("canceled" vs "cancelled", "Shipped" vs "shipped",
"high-priority" vs "high"). orders_recent returns the latest orders (so the service's spellings have been seen);
orders_search matches filter values exactly and answers an empty list on a miss.

Simulated model, stated plainly: it looks at recent orders, searches with the user's wording, and on an empty result
submits 0 unless it repairs the value. It repairs when the result carries a note naming the service's spelling and it
reads the note (prob. 1 - p_hallucinate; a note that only lists the values seen counts the same, the model maps
"high-priority" to "high"), or, without a note, with prob. NOTICE (it spots the spelling in the earlier
results itself). NOTICE = 0.15 is an assumption; SilentProbe (arXiv 2609.00035) saw agent loops repair none.
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results
from harness.tools.base import Tool
from harness.types import ToolSchema

NOTICE = 0.15
VARIANTS = (  # field, user's wording, service's spelling, other values of the field
    ("status", "canceled", "cancelled", ["shipped", "pending", "delivered"]),
    ("status", "Shipped", "shipped", ["cancelled", "pending", "delivered"]),
    ("priority", "high-priority", "high", ["low", "normal"]),
    ("status", "on hold", "on_hold", ["shipped", "pending", "delivered"]),
)
REGIONS = ["EU", "US", "APAC"]


class EmptyFilterTask(Task):
    family = "emptyfilter"
    targets = ("empty_result_value_hints",)  # the flag this family was built to measure (gate.target_families)
    max_steps = 10

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"emptyfilter-{seed}")
        self.field, self.said, self.real, others = VARIANTS[seed % len(VARIANTS)]
        self.region = r.choice(REGIONS)
        rows = []
        for i in range(r.randint(40, 70)):
            rows.append({"id": f"ord-{1000 + i}", "region": r.choice(REGIONS),
                         self.field: r.choice([self.real] * 2 + others),
                         "total": r.randint(10, 900)})
            if self.field == "priority":
                rows[-1]["status"] = r.choice(["shipped", "pending"])
        rows[0].update({self.field: self.real, "region": self.region})  # at least one match
        self.rows = rows
        self.count = sum(1 for x in rows if x[self.field] == self.real and x["region"] == self.region)
        self.state.update(submitted=[])

    def prompt(self) -> str:
        what = f"{self.said} orders" if self.field == "status" else f"{self.said} orders (priority)"
        return (f"How many {what} are there in the {self.region} region? Use the orders tools and submit the number "
                "with answer_submit, then finish.")

    def catalog(self) -> list[Tool]:
        def recent(ctx, args):
            return json.dumps({"orders": self.rows[-12:] + self.rows[:1]})

        def search(ctx, args):
            hits = [x for x in self.rows if all(x.get(k) == v for k, v in args.items() if k in (self.field, "region"))]
            return json.dumps({"orders": hits, "count": len(hits)})

        def submit(ctx, args):
            self.state["submitted"].append(str(args.get("value", "")).strip())
            return json.dumps({"received": True})

        obj = lambda props, req: {"type": "object", "properties": props, "required": req}  # noqa: E731
        return [
            Tool(ToolSchema("orders_recent", "The most recent orders.", obj({}, [])), recent, read_only=True),
            Tool(ToolSchema("orders_search", f"Find orders by exact field values (region, {self.field}).",
                            obj({"region": {"type": "string"}, self.field: {"type": "string"}}, [])),
                 search, read_only=True),
            Tool(ToolSchema("answer_submit", "Submit the answer.", obj({"value": {"type": "string"}}, ["value"])), submit),
        ]

    def check(self, ws: Path, result) -> bool:
        return self.state["submitted"] == [str(self.count)]

    def metrics(self, ws: Path) -> dict:
        return {"variant": self.said, "wrong_zero": self.state["submitted"] == ["0"]}

    def policy(self, view: View) -> list:
        if self.state["submitted"]:
            return [Finish(f"Submitted {self.state['submitted'][-1]}.")]
        if not call_results(view, "orders_recent"):
            return [Act("orders_recent", {}, kind="catalog")]
        runs = [(a, res) for a, res in call_results(view, "orders_search") if res]
        if not runs:
            return [Act("orders_search", {"region": self.region, self.field: self.said}, kind="catalog")]
        args, res = runs[-1]
        m = re.search(r'"count": (\d+)', res or "")
        n = int(m.group(1)) if m else 0
        if n > 0 or args.get(self.field) == self.real:
            return [Act("answer_submit", {"value": str(n)}, kind="catalog")]
        note = f'is spelled "{self.real}"'
        listed = "do not include what you sent"  # the note lists the values seen; the model maps its wording to one
        notice = 1.0 if view.profile.name == "oracle" else NOTICE  # the gold solver always checks the spelling
        spotted = view.draw("notice") < notice  # finds the spelling in the earlier results by itself
        heeded = (view.sees(note) or view.sees(listed)) and view.draw("heed") >= view.profile.p_hallucinate
        if spotted or heeded:  # a note never makes the model less likely to repair than without it
            return [Act("orders_search", {"region": self.region, self.field: self.real}, kind="catalog")]
        return [Act("answer_submit", {"value": "0"}, kind="catalog")]
