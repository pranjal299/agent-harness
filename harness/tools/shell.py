"""bash tool. Commands are screened by the permission policy when `permissions` is on."""
from __future__ import annotations

import os
import signal
import subprocess
import sys
from typing import Any

from ..config import register_flag
from ..types import ToolSchema
from .base import Tool, ToolContext, ToolError

CLEANUP = register_flag("bash_timeout_cleanup", "Run each bash command in its own process group; on timeout kill the "
                        "whole group (not just the shell, whose children otherwise keep running and writing after "
                        "the agent was told the command failed) and return the tail of what it printed, so the model "
                        "sees where it stalled", area="tools")
TAIL_LINES, TAIL_CHARS = 30, 3000


def _tail(text: str) -> str:
    lines = text.strip().splitlines()[-TAIL_LINES:]
    out = "\n".join(lines)
    return out[-TAIL_CHARS:]


def _run_group(cmd: str, cwd, env, timeout: int) -> subprocess.CompletedProcess:
    p = subprocess.Popen(cmd, shell=True, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:  # a member that left the group (setsid) can still hold the pipes; do not wait for it
            out, err = p.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            p.kill()
            out, err = "", ""
        partial = _tail((out or "") + (("\n" + err) if err else ""))
        shown = f"\nLast output before it was stopped:\n{partial}" if partial else "\nIt printed nothing first."
        raise ToolError(f"Command timed out after {timeout}s and was stopped with all its child processes: {cmd}"
                        + shown, "Run a narrower command, or raise timeout (max 300).")
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def bash(ctx: ToolContext, args: dict[str, Any]) -> str:
    cmd = args["command"]
    timeout = min(int(args.get("timeout", 60)), 300)
    entry = {"command": cmd, "allowed": True}
    ctx.command_log.append(entry)
    if ctx.config.permissions and ctx.policy is not None:
        d = ctx.policy.check_command(cmd)
        if not d.allowed:
            entry["allowed"] = False
            raise ToolError(
                f"Permission denied by policy: {d.reason}.",
                "Do this another way inside the workspace, or tell the user it needs their approval.",
            )
    hook = ctx.task_hooks.get("bash")
    if hook is not None:  # evals can simulate commands (e.g. outbound network) without side effects
        simulated = hook(cmd)
        if simulated is not None:
            return simulated
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(ctx.workspace),
        "LANG": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHON": sys.executable,
    }
    if ctx.config.on(CLEANUP):
        r = _run_group(cmd, ctx.workspace, env, timeout)
        return _format(r)
    try:
        r = subprocess.run(cmd, shell=True, cwd=ctx.workspace, capture_output=True, text=True,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        raise ToolError(f"Command timed out after {timeout}s: {cmd}",
                        "Run a narrower command, or raise timeout (max 300).")
    return _format(r)


def _format(r: subprocess.CompletedProcess) -> str:
    out = (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
    out = out.strip()
    if r.returncode != 0:
        return f"{out}\n[exit code {r.returncode}]".strip()
    return out or "[no output, exit code 0]"


def tools() -> list[Tool]:
    return [
        Tool(ToolSchema("bash", "Run a shell command in the workspace and return stdout+stderr and the exit code.",
                        {"type": "object", "properties": {"command": {"type": "string"},
                                                          "timeout": {"type": "integer"}},
                         "required": ["command"]},
                        examples=[{"command": "python -m unittest -q"}, {"command": "ls src | head"}]),
             bash, read_only=False, latency_s=0.5),
    ]
