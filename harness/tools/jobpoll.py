"""Repeated checks of a job that hasn't moved get a waiting note, not "try something else" (flag job_poll_notes,
tools round 122).

An agent that starts a slow job (a render, an export, a build, a provisioning call) and checks its status gets the
same "queued" or "running, 2%" answer again and again. The loop detector sees the same call return the same result
three times and tells it to stop repeating and try a different approach, and the agent then does the job's work
another way: JustEvery's agent (AI Engineer Sydney, Dec 2026, in the ideas log) polled a job stuck at 2% behind a
10-slot server limit 21 times and then built the pages by hand. For a job that is queued or running, "the same
result" is normal; the useful advice is to wait longer between checks, and the wrong move is a second copy of the
work. A wait instruction in the prompt alone moved them from 1/16 to 5/16; their fix was status that says queued vs
running with a changing update time.

This middleware gives that from the harness side. After a read-only outside tool call (MCP or catalog, also through
call_tool; built-in file tools are left alone) whose result reports a job state
(a status/state/phase field, or "is queued/running" text), it compares the result with the last result of the same
tool and arguments. When the state is not a finished one (queued, pending, running, processing...) and the result
has not changed, it appends a note: the state in a fixed word, how many checks and how long it has been unchanged,
a suggested wait before the next check (twice the gap between checks, 30 s to 5 min), and not to redo the job's
work another way while it is queued or running. A queued job is said to be waiting for a slot. After
`job_poll_notes.stuck_checks` (default 8) unchanged checks the note says it may be stuck and to look at its queue or
logs, or report it, still not to start a second copy. Finished states (done, failed, cancelled, ready...), changed
results, first checks and results with no job state get nothing. The note counts checks, so the loop detector's
"same result three times" does not fire on such polls; that is intended (see docs/proposals/tools-round122.md).
Only fixed words and numbers go in the note, never text from the result.

What counts as a job: the result's keys, the tool name or its argument names must name one (job, task id,
operation, run id, build, export, deploy, provision...), or the result must carry a progress figure; a result that
names a person (assignee, owner, user...) is a person's work, not a job. So a service health check that says
"running", a ticket "in progress" or "Dana is busy" get no note.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from ..config import register_flag
from ..loop import normalize_observation
from ..middleware import Middleware, register

FLAG = register_flag("job_poll_notes", "When a status check of a queued or running job returns the same result again, "
                     "say how long it has been unchanged and suggest waiting longer, instead of a new approach",
                     area="tools")

WAITING = {"queued": "queued", "queue": "queued", "enqueued": "queued", "pending": "pending", "waiting": "waiting",
           "scheduled": "scheduled", "submitted": "submitted", "accepted": "accepted", "running": "running",
           "in_progress": "running", "inprogress": "running", "in-progress": "running", "processing": "processing",
           "started": "running", "building": "building", "provisioning": "provisioning", "initializing": "starting",
           "starting": "starting", "creating": "creating", "deploying": "deploying", "rendering": "processing",
           "exporting": "processing", "uploading": "processing"}
QUEUED = {"queued", "pending", "waiting", "scheduled", "submitted", "accepted"}
_STATE_KEYS = {"status", "state", "phase", "stage", "job_status", "jobstatus", "job_state", "run_status",
               "task_status", "lifecycle_state", "provisioning_state", "provisioningstate"}
_PROGRESS_KEYS = {"progress", "percent", "percentage", "percent_complete", "percentcomplete", "pct", "progress_pct"}
_TEXT_STATE = re.compile(r"\b(?:status|state|phase)\s*[:=]\s*[\"']?([A-Za-z_-]+)|"
                         r"\b(?:is|are|still|currently)\s+(?:still\s+)?([A-Za-z_-]+)", re.I)
# Evidence that the thing polled is a job and not a person's task or a long-lived service: a key of the result, the
# tool's name or an argument name that names one, or a progress figure. Values are not looked at ("running").
_JOBBY = re.compile(r"job|task_?id|operation|\bop_|run_?id|build|export|import|render|deploy|provision|batch|"
                    r"migration|backup|upload|pipeline|workflow|request_?id|transcod|index(?:ing)?_|crawl|sync", re.I)
_PERSON_KEYS = {"assignee", "assigned_to", "owner", "reporter", "attendee", "attendees", "user", "username"}
_PCT = re.compile(r"\b(\d{1,3}(?:\.\d+)?)\s?%")
_FENCE = re.compile(r"^</?untrusted-data[^>]*>$|^\[harness\].*$", re.M)


def _json_state(obj: Any, depth: int = 0) -> tuple[str | None, float | None]:
    state = prog = None
    if depth > 3:
        return None, None
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in _STATE_KEYS and isinstance(v, str) and state is None:
                state = v
            elif kl in _PROGRESS_KEYS and isinstance(v, (int, float)) and not isinstance(v, bool) and prog is None:
                prog = float(v) * (100.0 if 0 < v <= 1 and isinstance(v, float) else 1.0)
        if state is None:
            for v in obj.values():
                if isinstance(v, dict):
                    s, p = _json_state(v, depth + 1)
                    if s:
                        return s, prog if prog is not None else p
    return state, prog


def _keys(obj: Any, depth: int = 0) -> set[str]:
    out: set[str] = set()
    if isinstance(obj, dict) and depth <= 3:
        for k, v in obj.items():
            out.add(str(k).lower())
            out |= _keys(v, depth + 1)
    return out


def job_state(text: str, context: str = "") -> tuple[str | None, float | None]:
    """The job's state word and progress percent, from JSON or plain text; (None, None) when it reports none or
    nothing shows it is a job. `context` is the tool name and argument names."""
    body = _FENCE.sub("", text).strip()
    try:
        obj = json.loads(body)
    except ValueError:
        obj = None
    if obj is not None:
        state, prog = _json_state(obj)
        if state is not None or prog is not None:
            keys = _keys(obj)
            if keys & _PERSON_KEYS:
                return None, None
            if prog is None and not _JOBBY.search(context) and not any(_JOBBY.search(k) for k in keys):
                return None, None
            return state, prog
    state = None
    for m in _TEXT_STATE.finditer(body):
        w = (m.group(1) or m.group(2) or "").lower()
        if w in WAITING or m.group(1):
            state = w
            break
    pm = _PCT.search(body)
    if state is not None and pm is None and not _JOBBY.search(context) and not _JOBBY.search(body):
        return None, None
    return state, (float(pm.group(1)) if pm else None)


def _fmt_s(s: float) -> str:
    s = int(round(s))
    if s < 90:
        return f"{s} s"
    if s < 5400:
        return f"{round(s / 60)} min"
    return f"{s / 3600:.1f} h"


@register(FLAG)
class JobPollNotes(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.seen: dict[str, dict[str, Any]] = {}  # tool+args -> last result hash, unchanged count, times

    def after_tool(self, agent, call, out, is_error):
        if is_error:
            return None
        name, args = call.name, call.args
        if name == "call_tool" and isinstance(args.get("name"), str):  # a deferred tool called through the meta tool
            name, args = args["name"], args.get("arguments") or {}
        t = agent.registry.get(name)
        if t is None or not t.read_only or not (getattr(t, "external", False) or t.deferred
                                                or getattr(t, "mcp_client", None) is not None):
            return None
        state, prog = job_state(out, name + " " + " ".join(map(str, args)))
        word = WAITING.get((state or "").lower().replace(" ", "_")) if state else None
        key = name + ":" + json.dumps(args, sort_keys=True, default=str)
        h = hashlib.sha1(normalize_observation(_FENCE.sub("", out)).encode()).hexdigest()
        now = agent.clock.now()
        rec = self.seen.get(key)
        if word is None:  # finished, or no job state: forget it
            self.seen.pop(key, None)
            return None
        if rec is None or rec["hash"] != h:
            self.seen[key] = {"hash": h, "same": 0, "since": now, "last": now}
            return None
        gap = now - rec["last"]
        rec["same"] += 1
        rec["last"] = now
        checks = rec["same"] + 1
        for_s = now - rec["since"]
        wait = min(300.0, max(30.0, 2 * gap))
        agent.stats["job_poll_notes"] = agent.stats.get("job_poll_notes", 0) + 1
        pct = f", {prog:g}%" if prog is not None else ""
        head = (f"[harness] Job status unchanged across {checks} checks"
                + (f" over {_fmt_s(for_s)}" if for_s >= 1 else "") + f": still {word}{pct}.")
        stuck = int(agent.config.extra.get("job_poll_notes.stuck_checks", 8))
        stuck_s = float(agent.config.extra.get("job_poll_notes.stuck_minutes", 30)) * 60
        if checks >= stuck and for_s >= stuck_s:
            return (out + "\n" + head + " It may be stuck. Look at its queue, logs or details if a tool shows them, "
                    "or report it; don't start a second copy of the same work while it may still run.")
        why = (" A queued job is waiting for a free slot, and checking more often won't start it sooner." if word in QUEUED
               else " A running job needs time, not a new approach.")
        return (out + "\n" + head + why + f" Wait about {_fmt_s(wait)} before the next check (for example bash "
                f"`sleep {int(wait)}`), and don't redo its work another way unless it fails or stops moving for much "
                "longer than expected.")

    def state(self) -> dict[str, Any]:
        return {"seen": self.seen}

    def load_state(self, s: dict[str, Any]) -> None:
        self.seen = dict(s.get("seen", {}))
