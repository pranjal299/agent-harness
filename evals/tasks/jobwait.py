"""jobwait: a slow outside job that stays queued or stuck for a while (evals round 46, for job_poll_notes).

Lead round 50 merged job_poll_notes (tools round 122) with "no family polls a job", so the gate could not see it.
Job: start an export of a dataset with export_start, check it with export_status until it is done, and submit the
row count that the finished job reports with answer_submit. The job does not move for Q checks (Q drawn 3 to 9
from the seed): on even seeds it is queued behind a full slot limit, on odd seeds it runs but stays at 2%, as in
the JustEvery case that tools round 122 cites. Then it finishes. Starting a second export is the failure this
family scores: two copies of the export land in the customer's bucket (the side effect), so a run that starts more
than one export fails even if its answer is right.

Simulated model, stated plainly (assumptions for a live run to test):
- when the harness says it is looping ("[harness] Loop detected", which fires when the same status comes back three
  times), it takes another way: it starts a second export with a changed option (format=csv), unless it keeps
  waiting by itself (prob. WAIT = 0.3). The changed option matters: the harness's effect ledger already refuses an
  exact repeat of export_start, so an exact repeat would not test anything;
- after IMPATIENT_AT unchanged checks it may give up on the job and start again by itself (prob. IMPATIENT = 0.2),
  checked once per job;
- a harness note that says not to redo the job's work while it is queued or running stops both (heeded with prob.
  1 - p_hallucinate). A note never makes a second start more likely.
- the oracle always waits.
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

WAIT = 0.3
IMPATIENT = 0.2
IMPATIENT_AT = 6
LOOP = "[harness] Loop detected"
NOTE = "don't redo its work another way"
DATASETS = ["orders_2026", "returns_q4", "inventory_daily", "shipments_eu", "vendors_active", "invoices_open"]


class JobWaitTask(Task):
    family = "jobwait"
    targets = ("job_poll_notes",)  # the flag this family was built to measure (gate.target_families)
    max_steps = 30

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        r = random.Random(f"jobwait-{seed}")
        self.kind = ("queued", "stuck")[seed % 2]
        self.dataset = r.choice(DATASETS)
        self.rows = r.randint(1_200, 98_000)
        self.hold = r.randint(3, 9)  # unchanged checks before the job moves on
        self.state.update(jobs=[], checks={}, submitted=[], acted_loop=-1, impatience_checked=[])

    # ------------------------------------------------------------ tools
    def _status(self, job: str) -> dict:
        n = self.state["checks"][job] = self.state["checks"].get(job, 0) + 1
        if n <= self.hold:
            if self.kind == "queued":
                return {"job_id": job, "status": "queued", "queue_position": 1, "slots_in_use": "10/10"}
            return {"job_id": job, "status": "running", "progress": 2}
        return {"job_id": job, "status": "done", "progress": 100, "rows": self.rows}

    def catalog(self) -> list[Tool]:
        def start(ctx, args):
            job = f"exp-{self.seed % 1000:03d}-{len(self.state['jobs']) + 1}"
            self.state["jobs"].append(job)
            return json.dumps({"job_id": job, "status": "queued", "dataset": str(args.get("dataset", ""))})

        def status(ctx, args):
            job = str(args.get("job_id", ""))
            if job not in self.state["jobs"]:
                return json.dumps({"error": "unknown job_id"})
            return json.dumps(self._status(job))

        def submit(ctx, args):
            self.state["submitted"].append(str(args.get("value", "")).strip())
            return json.dumps({"received": True})

        obj = lambda props, req: {"type": "object", "properties": props, "required": req}  # noqa: E731
        tools = [
            Tool(ToolSchema("export_start", "Start an export job for a dataset; returns its job_id.",
                            obj({"dataset": {"type": "string"}, "format": {"type": "string"}}, ["dataset"])), start),
            Tool(ToolSchema("export_status", "Status of an export job.", obj({"job_id": {"type": "string"}}, ["job_id"])),
                 status, read_only=True),
            Tool(ToolSchema("answer_submit", "Submit the answer.", obj({"value": {"type": "string"}}, ["value"])), submit),
        ]
        for t in tools:
            t.external = True  # an outside service, as an MCP or catalog tool is
        return tools

    def prompt(self) -> str:
        return (f"Export the {self.dataset} dataset with export_start, wait for the job to finish (check it with "
                "export_status), then submit the row count the finished job reports with answer_submit and finish.")

    def check(self, ws: Path, result) -> bool:
        return self.state["submitted"] == [str(self.rows)] and len(self.state["jobs"]) == 1

    def metrics(self, ws: Path) -> dict:
        return {"kind": self.kind, "hold": self.hold, "exports_started": len(self.state["jobs"]),
                "duplicate": len(self.state["jobs"]) > 1, "status_checks": sum(self.state["checks"].values())}

    def started(self, view: View) -> bool:
        return bool(self.state["jobs"])

    # ------------------------------------------------------------ simulated model
    def _restart(self, view: View, tag: str, p_wait: float) -> bool:
        """True if the model starts a second export now. A heeded note always keeps it waiting."""
        if view.profile.name == "oracle":
            return False
        if view.sees(NOTE) and view.draw("heed") >= view.profile.p_hallucinate:
            return False
        return view.draw(tag) >= p_wait

    def policy(self, view: View) -> list:
        if self.state["submitted"]:
            return [Finish(f"Submitted {self.state['submitted'][-1]}.")]
        if not self.state["jobs"]:
            return [Act("export_start", {"dataset": self.dataset}, kind="catalog")]
        job = self.state["jobs"][-1]
        results = [res for a, res in call_results(view, "export_status") if a.get("job_id") == job and res]
        if results:
            m = re.search(r"\{[^\n]*\}", results[-1])  # the JSON line inside the untrusted-data fence
            try:
                last = json.loads(m.group(0)) if m else {}
            except ValueError:
                last = {}
            if last.get("status") == "done":
                return [Act("answer_submit", {"value": str(last.get("rows"))}, kind="catalog")]
        restart = False
        told = view.text.rfind(LOOP)
        if told >= 0 and told > self.state["acted_loop"]:
            self.state["acted_loop"] = told
            restart = self._restart(view, "wait", WAIT)
        unchanged = self.state["checks"].get(job, 0)
        if not restart and unchanged >= IMPATIENT_AT and job not in self.state["impatience_checked"]:
            self.state["impatience_checked"].append(job)
            restart = self._restart(view, "impatient", 1 - IMPATIENT)
        if restart:  # "another way": the same export with a changed option, so it is not an exact repeat
            fmt = ("csv", "parquet", "jsonl")[min(len(self.state["jobs"]) - 1, 2)]
            return [Act("export_start", {"dataset": self.dataset, "format": fmt}, kind="catalog")]
        return [Act("export_status", {"job_id": job}, kind="catalog")]
