"""Reading what a background job prints after the bash call returns (tools round 28).

Two episodes through the real bash tool (via Agent._execute_call, so core output shaping applies):
- crash: the agent starts a worker with `&` and no redirect (the common move). The worker prints
  "ready", then exits with the reason "worker crashed: bad config" 0.6s later. The agent then waits
  and tries to use it. Measured: does the crash reason reach the model at all?
- poll: a build job prints 40 progress lines over about 1.2s, then "BUILD OK", and the agent checks on
  it four times, 0.5s apart. Without job logs a careful agent redirects to a file and reads it back
  (two arms: `cat build.log`, and `tail -n 5 build.log`); with job logs it starts the job plainly
  and polls with `sleep 0.5`. Measured: tokens the model reads across the polls, whether it saw
  "BUILD OK", and whether it was told the job had exited.

    python -m harness.tools.bench.shell_jobs
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import time
from pathlib import Path

from harness import Agent, HarnessConfig, tokens
from harness.models.scripted import ScriptedModel
from harness.tools import shell
from harness.types import ToolCall

PY = sys.executable
WORKER = ("import time\nprint('ready', flush=True)\ntime.sleep(0.6)\n"
          "raise SystemExit('worker crashed: bad config')\n")
BUILD = ("import time\nfor i in range(40):\n    print(f'compiling module {i:02d} of 40', flush=True)\n"
         "    time.sleep(0.03)\nprint('BUILD OK', flush=True)\n")


def _agent(cfg, ws):
    return Agent(ScriptedModel([]), ws, cfg)


def _bash(a, cmd, i=[0]):
    i[0] += 1
    _, text, _ = a._execute_call(ToolCall(f"j{i[0]}", "bash", {"command": cmd, "timeout": 10}))
    return text


def _cleanup(a):
    shell.stop_background(a.ctx.__dict__.get("bash_background", []))


def crash(cfg) -> dict:
    ws = Path(tempfile.mkdtemp(prefix="sh-jobs-"))
    a = _agent(cfg, ws)
    try:
        (ws / "worker.py").write_text(WORKER)
        texts = [_bash(a, f"{PY} worker.py & sleep 0.2; echo started")]
        texts.append(_bash(a, "sleep 1; echo 'trying the worker'"))
        joined = "\n".join(texts)
        return {"reason_seen": "worker crashed: bad config" in joined, "exit_told": "has exited" in joined}
    finally:
        _cleanup(a)
        shutil.rmtree(ws, ignore_errors=True)


def poll(cfg, arm: str) -> dict:
    ws = Path(tempfile.mkdtemp(prefix="sh-jobs-"))
    a = _agent(cfg, ws)
    try:
        (ws / "build.py").write_text(BUILD)
        if arm == "plain":
            start, check = f"{PY} build.py & sleep 0.1; echo started", "sleep 0.5"
        else:
            start = f"{PY} build.py > build.log 2>&1 & sleep 0.1; echo started"
            check = "sleep 0.5; cat build.log" if arm == "cat" else "sleep 0.5; tail -n 5 build.log"
        _bash(a, start)
        polls = [_bash(a, check) for _ in range(4)]
        joined = "\n".join(polls)
        return {"tokens": sum(tokens.count(t) for t in polls), "saw_ok": "BUILD OK" in joined,
                "exit_told": "has exited" in joined}
    finally:
        _cleanup(a)
        shutil.rmtree(ws, ignore_errors=True)


def main() -> str:
    on, off = HarnessConfig.full(), HarnessConfig.full().without("bash_job_logs")
    yn = {True: "yes", False: "no"}
    c_off, c_on = crash(off), crash(on)
    lines = ["Crash after start (no redirect):",
             f"- crash reason reaches the model: off {yn[c_off['reason_seen']]}, on {yn[c_on['reason_seen']]}",
             f"- told the job exited: off {yn[c_off['exit_told']]}, on {yn[c_on['exit_told']]}",
             "", "Polling a build job four times:",
             "| arm | tokens read | saw BUILD OK | told it exited |", "|---|---|---|---|"]
    for label, cfg, arm in [("off, redirect + cat", off, "cat"), ("off, redirect + tail -n 5", off, "tail"),
                            ("on, plain start + sleep", on, "plain")]:
        r = poll(cfg, arm)
        lines.append(f"| {label} | {r['tokens']} | {yn[r['saw_ok']]} | {yn[r['exit_told']]} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
