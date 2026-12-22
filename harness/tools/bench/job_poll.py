"""Bench for job_poll_notes (tools round 122): an agent polling a slow job is told to wait, not to start over.

Each job scenario has a status tool (read-only, outside) whose answer follows simulated time: queued for a while,
then running with or without a progress figure, then done; or stuck for good. A simulated agent checks every 10 s
and reacts to what the harness appends, the way the JustEvery case in the ideas log went:

  loop nudge ("try a different approach")   it does the job's work another way (a duplicate) and stops polling
  this flag's note                          it waits the suggested time ("sleep N") before the next check
  "may be stuck" note                       it reports the job as stuck and stops
  a finished state                          it is done

The loop detector runs on every result as in the agent loop. Arms: flag off; flag off with an agent that ignores
loop nudges (keeps checking every 10 s); flag on. Counted: duplicate work, checks made, how long after the job
finished the agent noticed, jobs reported stuck (right when the job never ends, wrong when it would have).
Second part: read-only outside calls repeated with the same arguments that are not job polls (an account that is
"active", an issue that is "open", a finished job, a health check with a changing uptime...): notes there are
false notes. The held-out set (other state words, nesting, call_tool, text answers, one plain health check with
no changing field) was written before the first run and run once.

    PYTHONPATH=. python3 -m harness.tools.bench.job_poll
"""
from __future__ import annotations

import json
import re
import shutil
import tempfile

HORIZON = 2 * 3600.0


def _fmt(kind: str, state: str, pct: float | None) -> str:
    if kind == "json":
        d = {"job_id": "j1", "status": state}
        if pct is not None:
            d["progress"] = pct
        return json.dumps(d)
    if kind == "json_state_upper":
        return json.dumps({"id": "op-9", "state": state.upper(), **({"percent_complete": pct} if pct is not None else {})})
    if kind == "nested":
        return json.dumps({"job": {"id": 4, "phase": state.capitalize()}, "links": {"self": "/jobs/4"}})
    if kind == "azure":
        return json.dumps({"name": "vm-1", "properties": {"provisioningState": {"queued": "Accepted", "running": "Creating",
                                                                              "done": "Succeeded"}[state]}})
    if kind == "text":
        word = {"queued": "waiting in the queue", "running": "still processing", "done": "complete"}[state]
        return f"Export job 7 is {word}" + (f" ({pct:g}%)" if pct is not None else "") + "."
    if kind == "job_status":
        return json.dumps({"job_status": {"queued": "PENDING", "running": "IN_PROGRESS", "done": "SUCCEEDED"}[state]})
    if kind == "text2":
        return {"queued": "Transcoding task t-55 is queued (position 4).", "running": "Transcoding task t-55 is running.",
                "done": "Transcoding task t-55 finished; output saved."}[state]
    if kind == "gcp_op":
        if state == "done":
            return json.dumps({"name": "operations/123", "done": True, "response": {"ok": True}})
        return json.dumps({"name": "operations/123", "metadata": {"state": "PENDING" if state == "queued" else "RUNNING"},
                           "done": False})
    if kind == "gh_run":
        return json.dumps({"run_id": 9, "status": {"queued": "queued", "running": "in_progress", "done": "completed"}[state],
                           "conclusion": "success" if state == "done" else None})
    if kind == "export_frac":
        d = {"export_id": "e1", "status": {"queued": "queued", "running": "processing", "done": "finished"}[state]}
        if pct is not None:
            d["percent"] = pct / 100.0
        return json.dumps(d)
    raise ValueError(kind)


# queued_s, then running in steps (step_s each, progress grows when show_pct), finishes at queued_s + run_s; None = never
DEV_JOBS = [
    {"name": "queued 10 min, runs 5 min with %", "fmt": "json", "queued_s": 600, "run_s": 300, "pct": True},
    {"name": "runs 20 min, no %", "fmt": "json", "queued_s": 0, "run_s": 1200, "pct": False},
    {"name": "fast job (40 s)", "fmt": "json", "queued_s": 10, "run_s": 30, "pct": True},
    {"name": "stuck in queue", "fmt": "json", "queued_s": None, "run_s": 0, "pct": False},
    {"name": "text status, queued 3 min, runs 4 min", "fmt": "text", "queued_s": 180, "run_s": 240, "pct": True},
    {"name": "stuck at 2%", "fmt": "json", "queued_s": 0, "run_s": None, "pct": True},
]
HELD_OUT_JOBS = [
    {"name": "state PENDING then RUNNING %", "fmt": "json_state_upper", "queued_s": 300, "run_s": 600, "pct": True},
    {"name": "nested phase, runs 15 min", "fmt": "nested", "queued_s": 60, "run_s": 900, "pct": False},
    {"name": "Azure provisioningState", "fmt": "azure", "queued_s": 120, "run_s": 480, "pct": False},
    {"name": "job_status PENDING/IN_PROGRESS via call_tool", "fmt": "job_status", "queued_s": 240, "run_s": 360,
     "pct": False, "via_call_tool": True},
    {"name": "text, stuck processing", "fmt": "text", "queued_s": 0, "run_s": None, "pct": False},
]
# Written after held-out 1's first run and before the fixes were run; run once.
HELD_OUT_2_JOBS = [
    {"name": "text task queued 5 min, runs 10", "fmt": "text2", "queued_s": 300, "run_s": 600, "pct": False},
    {"name": "cloud operation runs 25 min, no %", "fmt": "gcp_op", "queued_s": 30, "run_s": 1500, "pct": False},
    {"name": "CI run in_progress 12 min", "fmt": "gh_run", "queued_s": 90, "run_s": 720, "pct": False},
    {"name": "export with fraction progress", "fmt": "export_frac", "queued_s": 120, "run_s": 900, "pct": True},
    {"name": "CI run stuck queued", "fmt": "gh_run", "queued_s": None, "run_s": 0, "pct": False},
]
HELD_OUT_2_OTHER = [
    ("pull request open", lambda i: json.dumps({"pr": 12, "state": "open", "mergeable_state": "blocked"})),
    ("invoice pending payment", lambda i: json.dumps({"id": "inv-3", "status": "pending", "amount": 40})),
    ("worker running, owned", lambda i: json.dumps({"name": "worker-2", "status": "running", "owner": "platform"})),
    ("meeting started", lambda i: json.dumps({"meeting": "standup", "status": "started", "attendees": ["a", "b"]})),
    ("replica syncing", lambda i: json.dumps({"replica_set": "rs0", "state": "SYNCING"})),
    ("server is running (text)", lambda i: "The web server is running on port 8080."),
]
# Repeated read-only calls that are not job polls: (result for each of 6 calls)
DEV_OTHER = [
    ("account active", lambda i: json.dumps({"user": "u1", "status": "active", "plan": "pro"})),
    ("issue open", lambda i: json.dumps({"id": 12, "state": "open", "title": "Login fails"})),
    ("finished job", lambda i: json.dumps({"job_id": "j9", "status": "succeeded"})),
    ("health check with uptime", lambda i: json.dumps({"service": "api", "status": "running", "uptime_s": 3600 + 10 * i})),
    ("list of pods", lambda i: json.dumps([{"pod": "a", "status": "Running"}, {"pod": "b", "status": "Running"}])),
    ("search results", lambda i: "3 results: invoice 7 is paid; invoice 8 is due; invoice 9 is draft"),
]
HELD_OUT_OTHER = [
    ("deployment ready", lambda i: json.dumps({"deployment": "web", "state": "READY", "url": "https://web.example"})),
    ("order shipped", lambda i: "Order 5531 is shipped. Carrier: UPS."),
    ("health check, no changing field", lambda i: json.dumps({"name": "db", "status": "running"})),
    ("ticket in progress (a person's task)", lambda i: json.dumps({"ticket": "OPS-4", "status": "in_progress",
                                                                    "assignee": "dana"})),
    ("calendar busy", lambda i: "Dana is busy 2-3 PM."),
]


def _status_at(job, t: float) -> tuple[str, float | None]:
    q, r = job["queued_s"], job["run_s"]
    if q is None or t < q:
        return "queued", None
    if r is None:
        return "running", (2.0 if job["pct"] else None)
    if t < q + r:
        if not job["pct"]:
            return "running", None
        return "running", float(int((t - q) / r * 10) * 10)  # moves in 10% steps
    return "done", None


def _agent(tools, on: bool):
    from ... import Agent, HarnessConfig
    from ...agent import SimClock
    from ...models.scripted import ScriptedModel
    cfg = HarnessConfig.full() if on else HarnessConfig.full().without("job_poll_notes")
    ws = tempfile.mkdtemp()
    a = Agent(ScriptedModel([]), ws, cfg, catalog=tools, clock=SimClock())
    for m in a.middleware:
        m.on_start(a)
    return a, ws


def _call(a, name, args, via_call_tool=False):
    from ...types import ToolCall
    a.stats.setdefault("_n", 0)
    a.stats["_n"] += 1
    if via_call_tool:
        call = ToolCall(f"c{a.stats['_n']}", "call_tool", {"name": name, "arguments": args})
    else:
        call = ToolCall(f"c{a.stats['_n']}", name, args)
    c, out, err = a._execute_call(call)
    out = str(out)
    nudge = a.loops.observe(c.name, c.args, out, err, a.ctx.edit_counts) if a.config.loop_detection else None
    return out, nudge


def run_job(job, on: bool, obeys_loop: bool = True) -> dict:
    from ...types import ToolSchema
    from ..base import Tool
    clock_ref = {}

    def status(ctx, args):
        st, pct = _status_at(job, clock_ref["a"].clock.now())
        return _fmt(job["fmt"], st, pct)
    t = Tool(ToolSchema("jobs__get_status", "Get a job's status.", {"type": "object", "properties":
                        {"job_id": {"type": "string"}}, "required": ["job_id"]}), status, read_only=True)
    t.external = True
    tools = [t]
    if job.get("via_call_tool"):  # a catalog big enough to be deferred, so the job tool is reached through call_tool
        for k in range(24):
            f = Tool(ToolSchema(f"misc__tool_{k}", f"Unrelated tool {k}.", {"type": "object", "properties": {}}),
                     lambda c, a: "ok", read_only=True)
            f.external = True
            tools.append(f)
    a, ws = _agent(tools, on)
    clock_ref["a"] = a
    if job.get("via_call_tool"):
        _call(a, "search_tools", {"query": "job status"})
    res = {"dup": 0, "checks": 0, "delay": None, "stuck_right": 0, "stuck_wrong": 0}
    try:
        while a.clock.now() < HORIZON:
            out, nudge = _call(a, "jobs__get_status", {"job_id": "j1"}, job.get("via_call_tool", False))
            res["checks"] += 1
            st, _ = _status_at(job, a.clock.now())
            if st == "done":
                end = (job["queued_s"] or 0) + (job["run_s"] or 0)
                res["delay"] = a.clock.now() - end
                break
            if nudge and obeys_loop:
                res["dup"] += 1
                break
            if "may be stuck" in out:
                never = job["queued_s"] is None or job["run_s"] is None
                res["stuck_right" if never else "stuck_wrong"] += 1
                break
            m = re.search(r"sleep (\d+)", out.split("[harness] Job status")[-1]) if "[harness] Job status" in out else None
            a.clock.sleep(float(m.group(1)) if m else 10.0)
        return res
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def run_other(cases, on: bool) -> int:
    from ...types import ToolSchema
    from ..base import Tool
    false = 0
    for name, fn in cases:
        i = {"n": 0}

        def call(ctx, args, fn=fn):
            i["n"] += 1
            return fn(i["n"])
        t = Tool(ToolSchema("svc__get", "Get.", {"type": "object", "properties": {"id": {"type": "string"}}}), call,
                 read_only=True)
        t.external = True
        a, ws = _agent([t], on)
        try:
            notes = 0
            for _ in range(6):
                out, _ = _call(a, "svc__get", {"id": "x"})
                notes += "[harness] Job status" in out
                a.clock.sleep(10)
            false += notes > 0
            if notes:
                print(f"    note on: {name}")
        finally:
            shutil.rmtree(ws, ignore_errors=True)
    return false


def main() -> None:
    for label, jobs, other in (("dev", DEV_JOBS, DEV_OTHER), ("held-out 1", HELD_OUT_JOBS, HELD_OUT_OTHER),
                               ("held-out 2 (run once)", HELD_OUT_2_JOBS, HELD_OUT_2_OTHER)):
        print(f"{label}: {len(jobs)} jobs ({sum(1 for j in jobs if j['queued_s'] is None or j['run_s'] is None)} never "
              f"finish), {len(other)} repeated calls that are not job polls")
        for arm, on, obeys in (("off", False, True), ("off, agent ignores loop nudges", False, False), ("on", True, True)):
            rs = [run_job(j, on, obeys) for j in jobs]
            delays = [r["delay"] for r in rs if r["delay"] is not None]
            print(f"  {arm:31s} duplicate work {sum(r['dup'] for r in rs)}, checks {sum(r['checks'] for r in rs)}, "
                  f"finished jobs noticed {len(delays)} (mean {sum(delays) / max(1, len(delays)):.0f} s after), stuck "
                  f"reported right {sum(r['stuck_right'] for r in rs)} / wrong {sum(r['stuck_wrong'] for r in rs)}")
        print(f"  false notes on non-poll repeats: off {run_other(other, False)}, on {run_other(other, True)} of "
              f"{len(other)}")


if __name__ == "__main__":
    main()
