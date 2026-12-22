"""listarg: a list argument sent as one comma string (evals round 48, for list_shape_repair).

Lead round 52 merged list_shape_repair (tools round 124) with every gate family identical: no family's simulated
model ever sends a list as text. This one does. Job: set the values of a record with record_update (a list
parameter), then finish. The meant values are named in the prompt. Four schemas, by seed % 4:

- tags:    free strings, no description of a separator
- states:  strings from an enum
- emails:  strings with format email
- labels:  free strings, the parameter described as "comma-separated labels"

Simulated model, stated plainly: it sends the values as one comma string "a, b, c" with prob. P_STRING = 0.3
(an assumption; the Databricks case in tools round 124 is one tool, not a rate), otherwise as a JSON array. When
the call is refused, it sends the array next. The oracle always sends the array. The tool stores what it receives;
success is the stored list equal to the meant one. "Silent wrong" is a stored list that differs with no refusal
(strict_schema's coercion wraps a comma string as one item).
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results, ok
from harness.tools.base import Tool
from harness.types import ToolSchema

P_STRING = 0.3
KINDS = ("tags", "states", "emails", "labels")
WORDS = ["billing", "urgent", "vip", "renewal", "churn-risk", "enterprise", "trial", "partner", "escalated", "emea"]
STATES = ["open", "pending", "closed", "on-hold", "resolved", "waiting"]
PEOPLE = ["ana", "bo", "chen", "dee", "eli", "farah", "gus", "hana"]


class ListArgTask(Task):
    family = "listarg"
    targets = ("list_shape_repair",)  # the flag this family was built to measure (gate.target_families)
    max_steps = 8

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"listarg-{seed}")
        self.kind = KINDS[seed % 4]
        self.record = f"R-{r.randint(1000, 9999)}"
        n = r.randint(2, 4)
        if self.kind == "states":
            self.values = r.sample(STATES, n)
        elif self.kind == "emails":
            self.values = [f"{p}@{r.choice(['acme.com', 'example.org'])}" for p in r.sample(PEOPLE, n)]
        else:
            self.values = r.sample(WORDS, n)
        self.state.update(stored=[], targets=[], calls=0)

    def _item_schema(self) -> dict:
        if self.kind == "states":
            return {"type": "string", "enum": STATES}
        if self.kind == "emails":
            return {"type": "string", "format": "email"}
        return {"type": "string"}

    def catalog(self) -> list[Tool]:
        values = {"type": "array", "items": self._item_schema()}
        if self.kind == "labels":
            values["description"] = "Comma-separated labels for the record."

        def update(ctx, args):
            self.state["calls"] += 1
            v = args.get("values") or []
            self.state["stored"].append([v] if isinstance(v, str) else list(v))  # a service keeps a string as one item
            self.state["targets"].append(str(args.get("record_id", "")))
            return json.dumps({"record_id": args.get("record_id"), "values": args.get("values"), "saved": True})

        schema = {"type": "object", "properties": {"record_id": {"type": "string"}, "values": values},
                  "required": ["record_id", "values"]}
        return [Tool(ToolSchema("record_update", "Set the values of a record.", schema), update)]

    def prompt(self) -> str:
        return (f"Set the values of record {self.record} to exactly these, in this order: {', '.join(self.values)}. "
                "Use record_update, then finish.")

    def check(self, ws: Path, result) -> bool:
        # one update, to this record, with the meant values (a refused call never reaches the tool, so a resend after
        # a refusal is still one update; the grader audit's duplicate and wrong-target probes must fail)
        return self.state["stored"] == [self.values] and self.state["targets"] == [self.record]

    def metrics(self, ws: Path) -> dict:
        stored = self.state["stored"][-1] if self.state["stored"] else None
        return {"kind": self.kind, "silent_wrong": stored is not None and stored != self.values,
                "update_calls": self.state["calls"]}

    def started(self, view: View) -> bool:
        return bool(self.state["stored"]) or bool(call_results(view, "record_update"))

    def policy(self, view: View) -> list:
        res = call_results(view, "record_update")
        if res and ok(res[-1][1]) and self.state["stored"]:
            return [Finish(f"Set {self.record}.")]
        as_text = view.profile.name != "oracle" and not res and view.draw("shape") < P_STRING
        values = ", ".join(self.values) if as_text else list(self.values)
        return [Act("record_update", {"record_id": self.record, "values": values}, kind="catalog")]
