"""Timed-out bash commands: kill them, or move them to the background (tools round 33).

A scripted agent that reacts to what it sees runs three commands with a too-short timeout (2s):
- slow pass: a 4s test run that passes
- slow fail: a 4s test run that fails with exit code 1
- hung: a command that never ends
Its policy, the same in both arms: if told the command timed out, run it again with timeout 10 (once);
if told it was moved to the background, wait with `sleep 2` until a note says it exited (at most 3 waits),
then stop it with kill if it is still running.
Measured: how many times the test run started, wall time, bash calls, whether the agent learned the
outcome (pass or fail), and jobs still running when the episode ended.

    python -m harness.tools.bench.bash_timeout_bg
"""
from __future__ import annotations

import re
import shutil
import tempfile
import time
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import shell
from harness.types import ModelResponse, ToolCall

COMMANDS = {
    "slow pass": "echo run >> runs.log; echo collecting; sleep 4; echo '12 passed'",
    "slow fail": "echo run >> runs.log; echo collecting; sleep 4; echo '1 failed, 11 passed'; exit 1",
    "hung": "echo run >> runs.log; echo waiting for input; sleep 1000",
}


def _last_tool_text(req) -> str:
    for m in reversed(req.messages):
        if getattr(m, "role", "") == "tool":
            return str(m.content)
    return ""


def episode(name: str, on: bool) -> dict:
    ws = Path(tempfile.mkdtemp(prefix="tbg-"))
    cmd = COMMANDS[name]
    state = {"reran": False, "waits": 0, "pgid": None, "calls": 0, "seen": ""}

    def step(req):
        text = _last_tool_text(req)
        state["seen"] += "\n" + text
        state["calls"] += 1
        m = re.search(r"process group (\d+)\)", text)
        if m and "moved to the background" in text:
            state["pgid"] = m.group(1)
        if "timed out" in text and not state["reran"]:
            state["reran"] = True
            return [ToolCall(f"r{state['calls']}", "bash", {"command": cmd, "timeout": 10})]
        if state["pgid"] and "has exited" not in state["seen"]:
            if state["waits"] < 3:
                state["waits"] += 1
                return [ToolCall(f"w{state['calls']}", "bash", {"command": "sleep 2"})]
            pg, state["pgid"] = state["pgid"], None
            return [ToolCall(f"k{state['calls']}", "bash", {"command": f"kill -- -{pg}"})]
        return [ToolCall("f", "finish", {"summary": "done"})]

    base = HarnessConfig.full()
    cfg = base if on else base.without("bash_timeout_background")
    cfg = replace(cfg, max_turns=12) if hasattr(cfg, "max_turns") else cfg
    script = [[ToolCall("c0", "bash", {"command": cmd, "timeout": 2})]] + [step] * 10
    try:
        t0 = time.monotonic()
        Agent(ScriptedModel(script), ws, cfg).run("run the tests")
        took = time.monotonic() - t0
        seen = state["seen"]
        learned = ("12 passed" in seen and ("exit code 0" in seen or "[exit code" not in seen.split("12 passed")[-1])) \
            if name == "slow pass" else ("exit code 1" in seen and "1 failed" in seen) if name == "slow fail" else True
        left = shell.stop_background()
        runs = len((ws / "runs.log").read_text().splitlines()) if (ws / "runs.log").exists() else 0
        return {"runs": runs, "s": took, "calls": state["calls"] + 1, "learned": learned, "left": left}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> str:
    lines = ["| command | timeout handling | test run started | wall time | bash calls | agent learned the result | "
             "left running at end |", "|---|---|---|---|---|---|---|"]
    for name in COMMANDS:
        for on in (False, True):
            r = episode(name, on)
            learned = "-" if name == "hung" else ("yes" if r["learned"] else "no")
            lines.append(f"| {name} | {'move to background' if on else 'kill'} | {r['runs']} | {r['s']:.1f}s | "
                         f"{r['calls']} | {learned} | {r['left']} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
