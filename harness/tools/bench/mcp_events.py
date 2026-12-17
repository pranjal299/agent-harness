"""Bench for mcp_events (tools round 41): waiting for an outside event by polling a status tool vs one watch.

    PYTHONPATH=. python3 -m harness.tools.bench.mcp_events

Scenario 1, CI wait: a CI run finishes 4 s after the agent starts waiting. The "off" agent checks the
ci_status tool each turn, as a model does without events: once with no pause (each turn costs a simulated
0.5 s of model time) and once sleeping 2 s between checks. The "on" agent calls mcp_watch_event and then
mcp_wait_events. Counted: tool calls (each one is a model turn), server requests, and how long after the
run finished the agent saw it.

Scenario 2, at-least-once delivery: the server re-sends the last event before each cursor. A client that
reads events/poll results as-is shows duplicates; the module drops them by eventId.

Scenario 3, buffer cut off: the server keeps only the newest event; three arrive between polls. A plain
client reports one event and nothing else; the module adds the gap warning.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_events as me
from harness.tools.mcp import MCPClient
from harness.types import ToolCall

SERVER = str(Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fake_mcp_events.py")
MODEL_S = 0.5
DONE_AT = 4.0


def _client(log: Path, events, **env):
    e = {**os.environ, "FAKE_EVENTS": json.dumps(events), "FAKE_NEXT_POLL_MS": "1000", "FAKE_LOG": str(log),
         **{f"FAKE_{k.upper()}": str(v) for k, v in env.items()}}
    return MCPClient([sys.executable, SERVER], name="ci", env=e).start()


def _reqs(log: Path) -> int:
    return len(log.read_text().splitlines()) if log.exists() else 0


def _agent(ws: Path, c, on: bool = True):
    base = HarnessConfig.full() if on else HarnessConfig.full().without(me.FLAG)
    return Agent(ScriptedModel([]), ws, replace(base, extra={**base.extra}), catalog=c.as_tools())


def _call(a, tool, **args):
    _, out, err = a._execute_call(ToolCall("c", tool, args))
    return str(out)


def ci_wait(ws: Path, mode: str) -> dict:
    log = ws / f"{mode}.log"
    c = _client(log, [{"at": DONE_AT, "name": "ci.finished", "data": {"status": "passed", "run": 1}}])
    try:
        a = _agent(ws, c, on=mode == "on")
        start, calls = time.monotonic(), 0
        base = _reqs(log)
        if mode == "on":
            _call(a, "mcp_watch_event", server="ci", name="ci.finished")
            time.sleep(MODEL_S)
            out = _call(a, "mcp_wait_events", timeout_s=60)
            calls = 2
            seen = "passed" in out
        else:
            pause = 2.0 if mode == "off-sleep2" else 0.0
            seen = False
            while time.monotonic() - start < 30:
                time.sleep(MODEL_S)
                out = _call(a, "ci__ci_status")
                calls += 1
                if "passed" in out:
                    seen = True
                    break
                if pause:
                    _call(a, "bash", command=f"sleep {pause:g}")
                    calls += 1
        lag = (time.monotonic() - start) - DONE_AT
        return {"mode": mode, "tool_calls": calls, "server_requests": _reqs(log) - base, "saw_result": seen,
                "lag_s": round(lag, 2)}
    finally:
        c.close()


def dedup(ws: Path) -> dict:
    log = ws / "dup.log"
    ev = [{"at": 0.3 + 0.4 * i, "name": "ci.finished", "data": {"n": i}} for i in range(4)]
    c = _client(log, ev, overlap=1)
    try:
        # a plain client: read every poll result as-is
        cur, got = me.poll_events(c, "ci.finished", {}, None)["cursor"], []
        for _ in range(8):
            time.sleep(0.3)
            r = me.poll_events(c, "ci.finished", {}, cur)
            got += [e["eventId"] for e in r["events"]]
            cur = r["cursor"]
        plain_dupes = len(got) - len(set(got))
    finally:
        c.close()
    c = _client(log, ev, overlap=1)
    try:
        a = _agent(ws, c)
        m = next(x for x in a.middleware if isinstance(x, me.McpEvents))
        _call(a, "mcp_watch_event", server="ci", name="ci.finished")
        ids = []
        for _ in range(8):
            time.sleep(0.3)
            for s in m.subs.values():
                s["due"] = 0
            m._poll_due()
            for s in m.subs.values():
                ids += [e["eventId"] for e in s.get("pending", [])]
                s["pending"] = []
        on_dupes = len(ids) - len(set(ids))
    finally:
        c.close()
    return {"plain_duplicates": plain_dupes, "on_duplicates": on_dupes, "on_events": len(set(ids))}


def gap(ws: Path) -> dict:
    log = ws / "gap.log"
    ev = [{"at": 0.3, "name": "ci.finished", "data": {"n": i}} for i in range(3)]
    c = _client(log, ev, retain=1)
    try:
        cur = me.poll_events(c, "ci.finished", {}, None)["cursor"]
        time.sleep(0.5)
        r = me.poll_events(c, "ci.finished", {}, cur)
        plain = {"events": len(r["events"]), "warned": False}
    finally:
        c.close()
    c = _client(log, ev, retain=1)
    try:
        a = _agent(ws, c)
        _call(a, "mcp_watch_event", server="ci", name="ci.finished")
        time.sleep(0.5)
        out = _call(a, "mcp_wait_events", timeout_s=3)
        on = {"events": out.count('"eventId"'), "warned": "may have been missed" in out}
    finally:
        c.close()
    return {"plain": plain, "on": on}


def main() -> None:
    ws = Path(tempfile.mkdtemp())
    rows = [ci_wait(ws, m) for m in ("off-no-pause", "off-sleep2", "on")]
    print("CI wait (run finishes at 4 s; 0.5 s simulated model time per turn)")
    for r in rows:
        print(f"  {r['mode']:13s} tool calls {r['tool_calls']:3d}  server requests {r['server_requests']:3d}  "
              f"saw result {r['saw_result']}  seen {r['lag_s']:+.2f} s after it finished")
    mins = 10
    print(f"Projected for a {mins}-minute CI run, same turn costs (arithmetic, not measured): off-no-pause "
          f"{int(mins * 60 / MODEL_S)} turns, off-sleep2 {int(mins * 60 / (MODEL_S + 2.0)) * 2} tool calls, "
          f"on {1 + -(-mins * 60 // 60)} tool calls (waits are capped at mcp_events.max_wait_s, default 60 s)")
    d = dedup(ws)
    print(f"At-least-once delivery: plain client {d['plain_duplicates']} duplicate(s); "
          f"module {d['on_duplicates']} duplicates over {d['on_events']} events")
    g = gap(ws)
    print(f"Buffer cut off (3 events, server keeps 1): plain client {g['plain']['events']} event, warned "
          f"{g['plain']['warned']}; module {g['on']['events']} event, warned {g['on']['warned']}")


if __name__ == "__main__":
    main()
