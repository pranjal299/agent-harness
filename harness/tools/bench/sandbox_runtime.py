"""Bench for the sandbox runtime record and version gate (tools round 108).

Gate: one bash call in sandbox mode "always" under minimum versions above and below this machine's kernel and
unshare, fail open and closed. Counted: commands that ran inside a sandbox older than required with nothing said
(the gate's target), the same with a note (fail open keeps the old sandbox: it confines more than none),
commands run with no sandbox, refusals, and commands sandboxed as asked when the runtime is
new enough. "off" is the round 81 behaviour (no minimums read).

Resume: a session's state saved with one runtime record, loaded where the runtime differs (kernel, unshare,
user namespaces gone, another platform) or is the same, or saved by an older release with no record.
Counted: runs whose first bash result says the runtime changed.

    PYTHONPATH=. python3 -m harness.tools.bench.sandbox_runtime
"""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

GATE = [  # (label, min_kernel, min_unshare, fail, too_old)
    ("kernel newer than needed", "4.0", None, "open", False),
    ("unshare newer than needed", None, "2.30", "open", False),
    ("both newer than needed", "5.10", "2.35", "closed", False),
    ("kernel too old, fail open", "99.0", None, "open", True),
    ("kernel too old, fail closed", "99.0", None, "closed", True),
    ("unshare too old, fail open", None, "9.0", "open", True),
    ("unshare too old, fail closed", None, "9.0", "closed", True),
    ("patch level too old", None, "{unshare_next}", "closed", True),
]
RESUME = [  # (label, change to the saved record or None to drop it, mode, expect a note)
    ("same machine", {}, "always", False),
    ("kernel updated", {"kernel": "5.4.0-old"}, "always", True),
    ("older unshare", {"unshare": "2.20"}, "always", True),
    ("user namespaces were there", {"userns": "maybe"}, "always", True),
    ("another platform", {"platform": "darwin"}, "always", True),
    ("kernel changed, sandbox not in use", {"kernel": "5.4.0-old"}, "tainted", False),
    ("old checkpoint with no record", None, "always", False),
]


def _agent(extra):
    from harness import Agent, HarnessConfig
    from harness.models.scripted import ScriptedModel
    cfg = HarnessConfig.full()
    cfg.extra.update({"bash_os_sandbox.mode": "always", **extra})
    ws = tempfile.mkdtemp(prefix="sbxrt-")
    return Agent(ScriptedModel([]), ws, cfg), ws


def _bash(a):
    from harness.types import ToolCall
    _, out, err = a._execute_call(ToolCall("c", "bash", {"command": "echo hi"}))
    return str(out), err


def run_gate(on: bool) -> dict:
    from harness.tools import sandbox
    rt = sandbox.runtime()
    nxt = ".".join(map(str, sandbox._version(rt["unshare"])[:-1] + (sandbox._version(rt["unshare"])[-1] + 1,)))
    r = {"too_old_cases": sum(g[4] for g in GATE), "ran_in_too_old_sandbox_unnoted": 0, "ran_in_old_sandbox_with_note": 0, "ran_outside": 0,
         "refused": 0, "ok_cases": sum(not g[4] for g in GATE), "ok_sandboxed": 0}
    for label, mk, mu, fail, old in GATE:
        extra = {"bash_os_sandbox.fail": fail}
        if on:
            if mk:
                extra["bash_os_sandbox.min_kernel"] = mk
            if mu:
                extra["bash_os_sandbox.min_unshare"] = mu.format(unshare_next=nxt)
        a, ws = _agent(extra)
        try:
            for m in a.middleware:
                m.on_start(a)
            out, err = _bash(a)
            sandboxed = a.stats.get("sandbox_calls", 0) > 0
            if old:
                r["ran_in_too_old_sandbox_unnoted"] += sandboxed and "older than required" not in out
                r["ran_in_old_sandbox_with_note"] += sandboxed and "older than required" in out
                r["ran_outside"] += not err and not sandboxed
                r["refused"] += bool(err)
            else:
                r["ok_sandboxed"] += sandboxed and not err
        finally:
            shutil.rmtree(ws, ignore_errors=True)
    return r


def run_resume() -> dict:
    from harness.tools import sandbox
    r = {"changed": sum(x[3] for x in RESUME), "changed_noted": 0, "unchanged": sum(not x[3] for x in RESUME),
         "unchanged_noted": [], "errors": 0}
    for label, change, mode, expect in RESUME:
        a, ws = _agent({"bash_os_sandbox.mode": mode})
        try:
            mw = next(m for m in a.middleware if isinstance(m, sandbox.OsSandbox))
            saved = {"tainted_by": []}
            if change is not None:
                saved["runtime"] = {**sandbox.runtime(), **change}
            mw.load_state(json.loads(json.dumps(saved)))
            for m in a.middleware:
                m.on_start(a)
            out, err = _bash(a)
            r["errors"] += bool(err)
            noted = "resumed on a different sandbox runtime" in out
            if expect:
                r["changed_noted"] += noted
            elif noted:
                r["unchanged_noted"].append(label)
        finally:
            shutil.rmtree(ws, ignore_errors=True)
    return r


def run() -> dict:
    from harness.tools import sandbox
    return {"runtime": sandbox.runtime(), "available": sandbox.available(),
            "gate_off": run_gate(False), "gate_on": run_gate(True), "resume": run_resume()}


if __name__ == "__main__":
    print(json.dumps(run(), indent=1))
