"""A bare sleep that ends when a background job exits (tools round 34).

A 7s test run is started with a 2s timeout, so it is moved to the background (round 33). The scripted agent
then waits for it in one of two habits, until a note says the job exited:
- long sleeps: `sleep 20` each time
- short polls: `sleep 2` each time (at most 10)
Each habit runs with bash_sleep_wakes off and on. A hung command (never exits) with one `sleep 5` shows the
case where waking cannot help.
Measured: seconds until the agent knew the outcome, bash calls spent waiting.

    python -m harness.tools.bench.bash_wake
"""
from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.tools import shell
from harness.models.scripted import ScriptedModel
from harness.types import ToolCall

SLOW = "echo collecting; sleep 7; echo '12 passed'"
HUNG = "echo waiting; sleep 1000"


def _last(req) -> str:
    for m in reversed(req.messages):
        if getattr(m, "role", "") == "tool":
            return str(m.content)
    return ""


def episode(cmd: str, wait: float, max_waits: int, on: bool) -> dict:
    ws = Path(tempfile.mkdtemp(prefix="wake-"))
    st = {"waits": 0, "known_at": None, "seen": ""}
    t0 = time.monotonic()

    def step(req):
        st["seen"] += _last(req)
        if "has exited" in st["seen"]:
            if st["known_at"] is None:
                st["known_at"] = time.monotonic() - t0
            return [ToolCall("f", "finish", {"summary": "done"})]
        if st["waits"] < max_waits:
            st["waits"] += 1
            return [ToolCall(f"w{st['waits']}", "bash", {"command": f"sleep {wait:g}", "timeout": 60})]
        return [ToolCall("f", "finish", {"summary": "gave up"})]

    cfg = HarnessConfig.full() if on else HarnessConfig.full().without("bash_sleep_wakes")
    script = [[ToolCall("c0", "bash", {"command": cmd, "timeout": 2})]] + [step] * (max_waits + 2)
    try:
        Agent(ScriptedModel(script), ws, cfg).run("run the tests")
        took = time.monotonic() - t0
        shell.stop_background()
        return {"known": st["known_at"], "s": took, "waits": st["waits"]}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> str:
    lines = ["| job | waiting habit | bash_sleep_wakes | seconds until the outcome was known | waiting calls | "
             "episode seconds |", "|---|---|---|---|---|---|"]
    cases = [("7s test run", SLOW, "sleep 20", 20, 3), ("7s test run", SLOW, "sleep 2", 2, 10),
             ("hung command", HUNG, "sleep 5", 5, 1)]
    for job, cmd, habit, wait, n in cases:
        for on in (False, True):
            r = episode(cmd, wait, n, on)
            known = f"{r['known']:.1f}" if r["known"] is not None else "never"
            lines.append(f"| {job} | {habit} | {'on' if on else 'off'} | {known} | {r['waits']} | {r['s']:.1f} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
