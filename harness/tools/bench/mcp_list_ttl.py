"""MCP list and read cache hints, SEP-2549 ttlMs / cacheScope (tools round 39).

A stdio MCP server (tests/fixtures/fake_mcp_ttl.py) puts ttlMs on its tools/list, resources/list and
resources/read results and waits FAKE_DELAY_MS before each answer, like a remote server. Each scenario runs
with mcp_list_ttl off and on and counts the requests the server saw.

- session: load, then 5 mcp_list_resources calls, 6 reads of docs://a and 4 of docs://b, one edit of
  docs://a (which sends notifications/resources/updated) in the middle, and the reads after it must
  show the new text. Server ttlMs 60s, 80 ms per answer.
- silent change: a server with no change notices and a 0.5s tools TTL adds a tool at turn 2; turns are
  0.2s apart. When does the agent see the new tool?
- outage: the server stops answering list and read requests; the agent reads docs://a 5 times
  (request timeout 0.5s). Errors, and time spent waiting.
- old server: no ttlMs at all, same session: requests should be identical with the flag on and off.

    python -m harness.tools.bench.mcp_list_ttl
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config
from harness.types import ToolCall

SERVER = str(Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fake_mcp_ttl.py")


def _cfg(on: bool) -> HarnessConfig:
    return HarnessConfig.full() if on else HarnessConfig.full().without("mcp_list_ttl")


def _conf(log: Path, **env) -> dict:
    env = {"FAKE_LOG": str(log), **{k: str(v) for k, v in env.items()}}
    return {"mcpServers": {"s": {"command": sys.executable, "args": [SERVER], "env": env}}}


def _agent(ws, loaded, cfg) -> Agent:
    a = Agent(ScriptedModel([]), ws, cfg, catalog=loaded.tools)
    a.task_prompt = "t"
    return a


def _call(a, name, **args) -> tuple[str, bool]:
    _, out, err = a._execute_call(ToolCall("c", name, args))
    return str(out), bool(err)


def _lines(log: Path) -> list[str]:
    return log.read_text().splitlines() if log.exists() else []


def session(on: bool, ttl: bool = True) -> dict:
    ws = Path(tempfile.mkdtemp())
    log = ws / "req.log"
    env = {"FAKE_DELAY_MS": 80, **({"FAKE_TTL_MS": 60000, "FAKE_RES_TTL_MS": 60000} if ttl else {})}
    try:
        t0 = time.monotonic()
        with mcp_config.load(_conf(log, **env), _cfg(on), request_timeout_s=5) as loaded:
            a = _agent(ws, loaded, _cfg(on))
            wrong = 0
            plan = (["list"] * 2 + ["a", "b", "a"] * 2 + ["edit"] + ["list"] * 3 + ["a", "b", "a", "a"])
            edited = False
            for step in plan:
                if step == "list":
                    _call(a, "mcp_list_resources")
                elif step == "edit":
                    _call(a, "s__edit_doc")
                    edited = True
                else:
                    out, _ = _call(a, "mcp_read_resource", server="s", uri=f"docs://{step}")
                    if step == "a" and ("version 2" in out) != edited:
                        wrong += 1
            took = time.monotonic() - t0
        reqs = [ln for ln in _lines(log) if not ln.startswith("tools/call")]
        return {"requests": len(reqs), "wrong_reads": wrong, "seconds": round(took, 2)}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def silent_change(on: bool) -> dict:
    ws = Path(tempfile.mkdtemp())
    log = ws / "req.log"
    try:
        with mcp_config.load(_conf(log, FAKE_TTL_MS=500), _cfg(on), request_timeout_s=5) as loaded:
            a = _agent(ws, loaded, _cfg(on))
            seen = None
            for turn in range(1, 11):
                if turn == 2:
                    _call(a, "s__add_tool")
                else:
                    _call(a, "s__ping")
                if seen is None and a.registry.get("s__extra") is not None:
                    seen = turn
                time.sleep(0.2)
            relists = sum(1 for ln in _lines(log) if ln == "tools/list") - 1
        return {"seen_at_turn": seen if seen is not None else "never", "relists": relists}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def outage(on: bool) -> dict:
    ws = Path(tempfile.mkdtemp())
    log = ws / "req.log"
    try:
        with mcp_config.load(_conf(log, FAKE_RES_TTL_MS=0), _cfg(on), request_timeout_s=0.5) as loaded:
            a = _agent(ws, loaded, _cfg(on))
            _call(a, "mcp_read_resource", server="s", uri="docs://a")
            _call(a, "s__stall")
            errors, t0 = 0, time.monotonic()
            for _ in range(5):
                out, err = _call(a, "mcp_read_resource", server="s", uri="docs://a")
                errors += err or "version 1" not in out
            return {"errors": errors, "seconds_waiting": round(time.monotonic() - t0, 2)}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> None:
    print("session (ttlMs 60s, 80 ms per answer, 17 steps)")
    for on in (False, True):
        print(f"  {'on ' if on else 'off'}  {session(on)}")
    print("silent tool change (no notices, tools ttlMs 0.5s, tool added at turn 2, turns 0.2s apart)")
    for on in (False, True):
        print(f"  {'on ' if on else 'off'}  {silent_change(on)}")
    print("outage (server stops answering, 5 reads, timeout 0.5s)")
    for on in (False, True):
        print(f"  {'on ' if on else 'off'}  {outage(on)}")
    print("old server (no ttlMs), same session")
    for on in (False, True):
        print(f"  {'on ' if on else 'off'}  {session(on, ttl=False)}")


if __name__ == "__main__":
    main()
