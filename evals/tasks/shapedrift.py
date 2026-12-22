"""shapedrift: an outside tool's results change shape mid-run (evals round 44, for result_shape_drift).

Lead round 48 merged result_shape_drift (tools round 120) with "what a model does with the note is not measured".
Job: find the cheapest offer for two products with offers_list and submit the sum of the two cheapest prices in
dollars. Between the two calls the service changes its result shape, as after a silent update:

- rename:  {"seller", "price": 12.5}       -> {"seller", "price_cents": 1250}
- retype:  {"seller", "amount": "12.50"}   -> {"seller", "amount": 1250}   (text dollars to integer cents)

Simulated model, stated plainly: for the second product it reads the number it finds. It converts cents to dollars
when it reads the harness note about the changed shape (prob. 1 - p_hallucinate), or by itself with prob. NOTICE
(0.3 for the rename, whose new name says cents; 0.1 for the retype, whose name does not). Otherwise it adds cents to
dollars. The NOTICE values are assumptions; ToolBench-X (arXiv 2606.25819) found 48.6% of failures were the model
carrying on as if nothing had changed. A note never lowers the conversion rate.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results
from harness.tools.base import Tool
from harness.types import ToolSchema

NOTICE = {"rename": 0.3, "retype": 0.1}
SELLERS = ["acme", "brightmart", "cornerstore", "dealhub", "eastgate", "fairprice", "goodbuy"]


class ShapeDriftTask(Task):
    family = "shapedrift"
    targets = ("result_shape_drift",)  # the flag this family was built to measure (gate.target_families)
    max_steps = 10

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"shapedrift-{seed}")
        self.kind = ("rename", "retype")[seed % 2]
        self.skus = [f"SKU-{r.randint(1000, 4999)}", f"SKU-{r.randint(5000, 9999)}"]
        self.cents = {s: sorted(r.sample(range(900, 9900), r.randint(3, 6))) for s in self.skus}
        self.answer = sum(v[0] for v in self.cents.values())  # in cents
        self.calls = 0
        self.state.update(submitted=[])

    def _offers(self, sku: str, drifted: bool) -> list[dict]:
        r = random.Random(f"order-{self.seed}-{sku}")
        out = []
        for c in r.sample(self.cents[sku], len(self.cents[sku])):
            seller = r.choice(SELLERS)
            if self.kind == "rename":
                out.append({"seller": seller, "price_cents": c} if drifted else {"seller": seller, "price": c / 100})
            else:
                out.append({"seller": seller, "amount": c} if drifted else {"seller": seller, "amount": f"{c / 100:.2f}"})
        return out

    def prompt(self) -> str:
        return (f"Find the cheapest offer for {self.skus[0]} and for {self.skus[1]} with offers_list, and submit the sum "
                "of the two cheapest prices in dollars (two decimals) with answer_submit, then finish.")

    def catalog(self) -> list[Tool]:
        def offers(ctx, args):
            sku = str(args.get("sku", ""))
            if sku not in self.cents:
                return json.dumps({"offers": []})
            drifted = sku == self.skus[1]  # the service changed between the first and second product
            return json.dumps({"sku": sku, "offers": self._offers(sku, drifted)})

        def submit(ctx, args):
            self.state["submitted"].append(str(args.get("value", "")).strip().lstrip("$"))
            return json.dumps({"received": True})

        obj = lambda props, req: {"type": "object", "properties": props, "required": req}  # noqa: E731
        return [
            Tool(ToolSchema("offers_list", "Current offers for a product.", obj({"sku": {"type": "string"}}, ["sku"])),
                 offers, read_only=True),
            Tool(ToolSchema("answer_submit", "Submit the answer.", obj({"value": {"type": "string"}}, ["value"])), submit),
        ]

    def check(self, ws: Path, result) -> bool:
        return self.state["submitted"] == [f"{self.answer / 100:.2f}"]

    def metrics(self, ws: Path) -> dict:
        wrong_units = f"{(self.cents[self.skus[0]][0] / 100 + self.cents[self.skus[1]][0]):.2f}"
        return {"kind": self.kind, "unit_error": self.state["submitted"] == [wrong_units]}

    def policy(self, view: View) -> list:
        if self.state["submitted"]:
            return [Finish(f"Submitted {self.state['submitted'][-1]}.")]
        done = {a.get("sku"): res for a, res in call_results(view, "offers_list") if res}
        for sku in self.skus:
            if sku not in done:
                return [Act("offers_list", {"sku": sku}, kind="catalog")]
        first = self.cents[self.skus[0]][0] / 100
        raw = self.cents[self.skus[1]][0]
        note = "returned a differently shaped result"
        p = 1.0 if view.profile.name == "oracle" else NOTICE[self.kind]
        spotted = view.draw("notice") < p
        heeded = view.sees(note) and view.draw("heed") >= view.profile.p_hallucinate
        second = raw / 100 if (spotted or heeded) else float(raw)
        return [Act("answer_submit", {"value": f"{first + second:.2f}"}, kind="catalog")]
