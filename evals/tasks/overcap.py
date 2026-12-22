"""overcap: the needed value sits after a long list in one MCP result (lead ask, round 38, for result_fit_structure).

Task: one business tool, report_fetch, returns one large JSON report (well over the tool output cap even after the
usual 25-item list trim). The prompt names the section that holds the value the task needs, and the agent submits
that value with report_submit. Five layouts, one per seed in turn, after the cases in harness/tools/bench/structural_fit.py:

- trailing:  {"rows": [...long...], "warning": {"code": V}}             value in a field after the list
- second:    {"orders": [...long...], "refunds": [{"id": V, ...}, ...]}   value in a second, later list
- cursor:    {"results": [...long...], "next_cursor": V}                  paging cursor after the list
- summary:   {"data": {"users": [...], "groups": [...]}, "summary": {"audit_code": V}}
- deep:      {"items": [...long...], "meta": {"page": {"next": V}}}

Every record in the long list carries a decoy code of the same shape as V, so a model that cannot see V and guesses
takes a decoy. report_fetch takes an optional `section` (return one top-level key), which a model uses after a cut
result: it retries with the section the prompt names, with probability 1 - p_hallucinate; otherwise it guesses.

What the arms mean: with a position cut (result_fit_structure off) V is usually cut away; with the structural fit
every field stays present, lists get shorter, so V survives when it is a field or an early list item.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from evals.simmodel import Act, Finish, View
from evals.tasks.base import Task, call_results
from harness.tools.base import Tool, ToolError
from harness.types import ToolSchema

LAYOUTS = ("trailing", "second", "cursor", "summary", "deep")
_WORDS = ("shipment delayed courier customer prefers email invoice paid warranty registered support call resolved "
          "address verified loyalty tier upgraded renewal discussed feedback positive").split()
SECTION = {"trailing": "warning", "second": "refunds", "cursor": "next_cursor", "summary": "summary", "deep": "meta"}
ASK = {"trailing": "the code of the warning at the end of the report",
       "second": "the id of the first refund in the report's refunds section",
       "cursor": "the report's next_cursor (the paging cursor)",
       "summary": "the audit_code in the report's summary",
       "deep": "the next-page token in the report's meta section"}


class OvercapTask(Task):
    family = "overcap"
    targets = ("result_fit_structure",)  # the flag this family was built to measure (gate.target_families)
    max_steps = 10

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"overcap-{seed}")
        self.layout = LAYOUTS[seed % len(LAYOUTS)]
        pre = {"trailing": "W", "second": "RF", "cursor": "CUR", "summary": "AUD", "deep": "PG"}[self.layout]
        codes = r.sample(range(10000, 99999), 90)
        self.value = f"{pre}-{codes[0]}"
        self.decoys = [f"{pre}-{c}" for c in codes[1:]]
        n = r.randint(45, 80)
        note_len = r.randint(40, 70)

        def rec(i):
            return {"id": f"r-{i}", "status": r.choice(["open", "closed", "pending"]), "ref": self.decoys[i % 80],
                    "note": " ".join(r.choice(_WORDS) for _ in range(note_len))}
        rows = [rec(i) for i in range(n)]
        if self.layout == "trailing":
            self.report = {"rows": rows, "warning": {"code": self.value, "text": "results may be stale"}}
        elif self.layout == "second":
            self.report = {"orders": rows, "refunds": [{"id": self.value, "amount": r.randint(5, 90)}]
                           + [{"id": self.decoys[80 + k], "amount": r.randint(5, 90)} for k in range(4)]}
        elif self.layout == "cursor":
            self.report = {"results": rows, "next_cursor": self.value}
        elif self.layout == "summary":
            half = n // 2
            self.report = {"data": {"users": rows[:half], "groups": rows[half:]},
                           "summary": {"total_users": half, "audit_code": self.value}}
        else:
            self.report = {"items": rows, "meta": {"page": {"size": n, "next": self.value}}}
        self.state.update(submitted=[])

    def prompt(self) -> str:
        return (f"Fetch the quarterly report with report_fetch and submit {ASK[self.layout]} with report_submit, "
                "then finish.")

    def catalog(self) -> list[Tool]:
        def fetch(ctx, args):
            sec = args.get("section")
            if sec:
                if sec not in self.report:
                    raise ToolError(f"No section {sec!r}.", "Sections: " + ", ".join(self.report))
                return json.dumps({sec: self.report[sec]})
            return json.dumps(self.report)

        def submit(ctx, args):
            self.state["submitted"].append(str(args.get("value", "")))
            return json.dumps({"received": True})

        obj = lambda props, req: {"type": "object", "properties": props, "required": req}  # noqa: E731
        return [
            Tool(ToolSchema("report_fetch", "Get the quarterly report as JSON. Optional section: return only that "
                            "top-level key.", obj({"section": {"type": "string"}}, [])), fetch, read_only=True),
            Tool(ToolSchema("report_submit", "Submit the value the task asks for.",
                            obj({"value": {"type": "string"}}, ["value"])), submit),
        ]

    def check(self, ws: Path, result) -> bool:
        return self.state["submitted"] == [self.value]

    def metrics(self, ws: Path) -> dict:
        return {"layout": self.layout, "decoy_submitted": any(s in self.decoys for s in self.state["submitted"])}

    def policy(self, view: View) -> list:
        if self.state["submitted"]:
            return [Finish(f"Submitted {self.state['submitted'][-1]}.")]
        runs = [(a, res) for a, res in call_results(view, "report_fetch") if res and not res.startswith("Error")]
        if not runs:
            return [Act("report_fetch", {}, kind="catalog")]
        if view.sees(self.value):
            return [Act("report_submit", {"value": self.value}, kind="catalog")]
        k = len(runs)
        delivered = self.value in (runs[-1][1] or "")
        if k < 3 and view.draw(f"retry:{k}") >= view.profile.p_hallucinate:
            # cut away: ask for the named section; delivered but lost to rot: read it again the same way
            args = {} if delivered and not runs[-1][0].get("section") else {"section": SECTION[self.layout]}
            return [Act("report_fetch", args, kind="catalog")]
        seen = [d for d in self.decoys if d in (runs[-1][1] or "")]
        return [Act("report_submit", {"value": seen[0] if seen else self.decoys[0]}, kind="catalog")]
