"""bash tool. Commands are screened by the permission policy when `permissions` is on."""
from __future__ import annotations

import os
import subprocess
import sys
from typing import Any

from ..types import ToolSchema
from .base import Tool, ToolContext, ToolError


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
    try:
        r = subprocess.run(cmd, shell=True, cwd=ctx.workspace, capture_output=True, text=True,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        raise ToolError(f"Command timed out after {timeout}s: {cmd}",
                        "Run a narrower command, or raise timeout (max 300).")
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
