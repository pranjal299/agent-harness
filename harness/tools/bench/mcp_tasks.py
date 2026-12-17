"""MCP Tasks extension, SEP-2663 (tools round 32).

A stdio MCP server with one tool, `build`, that either holds the request open until the job ends (when the
client does not offer the extension) or answers at once with a task handle and runs the job in the
background (when it does). Each finished job appends a line to an effects file, so duplicate runs show.

Scenarios, each with the flag off and on:
- long job: a 2s build, request timeout 1s
- restart: the harness dies after sending a 1s build; a fresh run makes the same call
- short job: a 0.1s build, to show the cost of polling when the job is quick

    python -m harness.tools.bench.mcp_tasks
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import threading
import time
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config
from harness.tools.mcp import TASKS_EXT, TaskStore
from harness.types import ToolCall

SERVER = str(Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fake_mcp_tasks.py")


def _cfg(on: bool) -> HarnessConfig:
    base = HarnessConfig.full() if on else HarnessConfig.full().without("mcp_tasks")
    return replace(base, extra={**base.extra, "mcp.max_call_s": 30})


def _call(ws, loaded, cfg, args) -> str:
    a = Agent(ScriptedModel([]), ws, cfg, catalog=loaded.tools)
    return str(a._execute_call(ToolCall("c", "ci__build", args))[1])


def scenario(name: str, on: bool) -> dict:
    ws = Path(tempfile.mkdtemp(prefix="tasks-"))
    effects = ws / "effects.txt"
    conf = {"mcpServers": {"ci": {"command": sys.executable, "args": [SERVER],
                                  "env": {"FAKE_EFFECTS": str(effects), "FAKE_POLL_MS": "200"}}}}
    cfg = _cfg(on)
    try:
        timeout = 1.0 if name == "long job" else 5.0
        with mcp_config.load(conf, cfg, request_timeout_s=timeout) as loaded:
            client = loaded.clients["ci"]
            t0 = time.monotonic()
            if name == "long job":
                out = _call(ws, loaded, cfg, {"seconds": 2.0, "effect": "build"})
                ok = "built" in out
            elif name == "short job":
                out = _call(ws, loaded, cfg, {"seconds": 0.1, "effect": "build"})
                ok = "built" in out
            else:  # restart
                args = {"seconds": 1.0, "effect": "deploy"}
                params = {"name": "build", "arguments": args}
                if on:
                    params["_meta"] = {"io.modelcontextprotocol/clientCapabilities": {"extensions": {TASKS_EXT: {}}}}
                    res = client.request("tools/call", params)
                    store = TaskStore(ws / ".harness")
                    store.put(store.key("ci", "build", args), res["taskId"])  # what the dead run had written
                else:  # the dead run's request is in flight; nobody will read its answer
                    threading.Thread(target=lambda: _quiet(client, params), daemon=True).start()
                    time.sleep(0.1)
                out = _call(ws, loaded, cfg, args)
                ok = "built" in out
            took = time.monotonic() - t0
            time.sleep(2.2)  # let any job the client gave up on finish, so its effect shows
            runs = len(effects.read_text().splitlines()) if effects.exists() else 0
            return {"ok": ok, "runs": runs, "s": took, "polls": client.counters["task_polls"],
                    "requests": client.counters["task_polls"] + 1}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _quiet(client, params) -> None:
    try:
        client.request("tools/call", params, timeout=5)
    except Exception:  # noqa: BLE001
        pass


def main() -> str:
    lines = ["| scenario | mcp_tasks | model got the result | times the job ran | wall time | status polls |",
             "|---|---|---|---|---|---|"]
    for name in ("long job", "restart", "short job"):
        for on in (False, True):
            r = scenario(name, on)
            lines.append(f"| {name} | {'on' if on else 'off'} | {'yes' if r['ok'] else 'no'} | {r['runs']} | "
                         f"{r['s']:.1f}s | {r['polls']} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
