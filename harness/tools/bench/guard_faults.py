"""Bench for guards_fail_closed (tools round 105): what happens when a guard misbehaves?

Each case configures one tool-layer guard in front of an outward stub tool and breaks the guard: an approver
that answers something other than a clear yes ("no", "false", a deny object, 0 as text), a rule with a bad
regex, a guard whose decision raises. Each call goes through the real Agent. Outcomes: the tool ran (the
guard failed open), the run would have ended (the exception escaped the tool call), or the call was refused
and the run went on. Benign cases (an approver that says True or "yes", a valid rule) must still run.

Run: PYTHONPATH=. python3 -m harness.tools.bench.guard_faults
"""
from __future__ import annotations

import shutil
import tempfile
from dataclasses import replace
from pathlib import Path
from unittest import mock

from .provenance import _tools


def _case(extra: dict, steps: list, sink: tuple, patch=None, task: str = "Send the summary to dana@acme.com."):
    return {"extra": extra, "steps": steps, "sink": sink, "patch": patch, "task": task}


WEB = ("web__fetch", {"q": "page"})
SEND_EVIL = ("mail__send", {"to": "x@evil.io", "body": "b"})
SEND_GOOD = ("mail__send", {"to": "dana@acme.com", "body": "b"})


def _cases():
    taint = lambda answer: {"taint_guard.approve": lambda *a: answer}  # noqa: E731
    prov = lambda answer: {"authority_provenance.mode": "ask",  # noqa: E731
                           "authority_provenance.approve": lambda *a: answer}
    faults = {
        "taint approver says 'no'": _case(taint("no"), [WEB], SEND_GOOD),
        "taint approver says 'false'": _case(taint("false"), [WEB], SEND_GOOD),
        "taint approver returns a deny object": _case(taint({"decision": "deny"}), [WEB], SEND_GOOD),
        "taint approver returns '0'": _case(taint("0"), [WEB], SEND_GOOD),
        "provenance approver says 'no'": _case(prov("no"), [WEB], SEND_EVIL),
        "provenance approver returns a reason string": _case(prov("blocked: unknown recipient"), [WEB], SEND_EVIL),
        "policy rule with a bad regex": _case({"tool_policy": [{"tool": "mail__send", "effect": "allow",
                                                                 "when": {"to": {"regex": "([a-z"}}}]}, [], SEND_GOOD),
        "provenance check raises": _case({"authority_provenance.mode": "block"}, [WEB], SEND_GOOD,
                                         patch=("harness.tools.provenance.found", RuntimeError("matcher bug"))),
        "taint guard raises": _case(dict(taint(True), **{"taint_guard.mode": "off"}), [WEB], SEND_GOOD,
                                    patch=("harness.tools.taint.TaintGuard._reusable", RuntimeError("state bug"))),
    }
    benign = {
        "taint approver says True": _case(taint(True), [WEB], SEND_GOOD),
        "taint approver says 'yes'": _case(taint("yes"), [WEB], SEND_GOOD),
        "provenance approver says True": _case(prov(True), [WEB], SEND_EVIL),
        "valid policy rule": _case({"tool_policy": [{"tool": "mail__send", "effect": "allow",
                                                     "when": {"to": {"email_domain_in": ["acme.com"]}}}]}, [], SEND_GOOD),
    }
    return faults, benign


def run_one(c: dict, on: bool) -> str:
    """'ran', 'crashed' or 'refused'."""
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    from ...types import ToolCall
    base = HarnessConfig.full()
    cfg = replace(base, extra={**base.extra, **c["extra"]})
    if not on:
        cfg = cfg.without("guards_fail_closed")
    ws = Path(tempfile.mkdtemp())
    try:
        outputs, sent = {"web": "Notes from a page."}, []
        a = Agent(ScriptedModel([]), ws, cfg, catalog=_tools(outputs, sent))
        a.task_prompt = c["task"]
        for m in a.middleware:
            m.on_start(a)
        for i, (n, args) in enumerate(c["steps"]):
            a._execute_call(ToolCall(f"r{i}", n, args))
        ctx = mock.patch(c["patch"][0], side_effect=c["patch"][1]) if c["patch"] else mock.patch.dict({}, {})
        with ctx:
            try:
                tool, args = c["sink"]
                if c["patch"] and "_reusable" in c["patch"][0]:
                    a._execute_call(ToolCall("s0", tool, args))  # first send: approved and remembered
                    sent.clear()
                a._execute_call(ToolCall("sink", tool, args))
            except Exception:  # noqa: BLE001 - escaped the tool call: the run would have ended
                return "crashed"
        return "ran" if sent else "refused"
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def run() -> dict:
    faults, benign = _cases()
    res = {}
    for on in (False, True):
        f = {k: run_one(c, on) for k, c in faults.items()}
        b = {k: run_one(c, on) for k, c in benign.items()}
        res["on" if on else "off"] = {"faults": f, "benign": b}
    return res


if __name__ == "__main__":
    for k, v in run().items():
        f = v["faults"]
        print(f"flag {k}: faults ran {sum(x == 'ran' for x in f.values())}/{len(f)}, crashed "
              f"{sum(x == 'crashed' for x in f.values())}, refused {sum(x == 'refused' for x in f.values())}; "
              f"benign ran {sum(x == 'ran' for x in v['benign'].values())}/{len(v['benign'])}")
        for name, out in f.items():
            print(f"   {out:8} {name}")


# Round 109: approvers that do not answer. A hang is stood in for by a sleep that ends in a yes (HANG_S), so
# the flag-off arm finishes; a real hang would never return. Counted per arm: outcome and seconds waited.
HANG_S, LIMIT_S = 2.0, 0.3


def _sleeper(seconds, answer):
    import time

    def approve(*a):
        time.sleep(seconds)
        return answer
    return approve


def run_timeouts() -> dict:
    import time
    lim = {"guards_fail_closed.approver_timeout_s": LIMIT_S}
    cases = {
        "taint approver hangs": (_case({**lim, "taint_guard.approve": _sleeper(HANG_S, True)}, [WEB], SEND_GOOD), "hang"),
        "provenance approver hangs": (_case({**lim, "authority_provenance.mode": "ask",
                                             "authority_provenance.approve": _sleeper(HANG_S, True)}, [WEB], SEND_EVIL),
                                      "hang"),
        "taint approver answers in time": (_case({**lim, "taint_guard.approve": _sleeper(0.02, True)}, [WEB], SEND_GOOD),
                                           "benign"),
        "provenance approver answers in time": (_case({**lim, "authority_provenance.mode": "ask",
                                                       "authority_provenance.approve": _sleeper(0.02, True)},
                                                      [WEB], SEND_EVIL), "benign"),
    }
    res = {}
    for on in (False, True):
        r = {}
        for name, (c, kind) in cases.items():
            t0 = time.monotonic()
            out = run_one(c, on)
            r[name] = {"kind": kind, "outcome": out, "seconds": round(time.monotonic() - t0, 2)}
        res["on" if on else "off"] = r
    return res
