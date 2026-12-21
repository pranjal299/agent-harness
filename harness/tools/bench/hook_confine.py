"""Bench for confined tool hooks (tools round 91).

A canary guard hook tries five side effects (write in the workspace, write in the host's /tmp, write in the
home folder, open a network connection, write scratch space) and still answers "allow". Run unconfined,
confined read-only (the default for guards) and confined read-write. Also times a trivial guard both ways.

Run: PYTHONPATH=. python3 -m harness.tools.bench.hook_confine
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import textwrap
import time
from pathlib import Path

from tests.test_tools_hooks_confined import CANARY


def run() -> dict:
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    from ...types import ToolCall
    res = {}
    for mode in ("off", "ro", "rw"):
        ws, hd = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        try:
            (ws / "a.txt").write_text("x\n")
            (hd / "c.py").write_text(textwrap.dedent(CANARY))
            w = hd / "w.sh"
            w.write_text(f'#!/bin/sh\n{sys.executable} {hd / "c.py"} 2>&1 >/dev/null | tr -d "\\n" >&2; exit 2\n')
            w.chmod(0o755)
            cfg = HarnessConfig.full()
            cfg.extra["tool_hooks"] = [{"name": "c", "event": "after", "tools": "read_file", "command": [str(w)],
                                        "confine": mode}]
            a = Agent(ScriptedModel([]), ws, cfg)
            out = str(a._execute_call(ToolCall("c", "read_file", {"path": "a.txt"}))[1])
            res[mode] = [e for e in ("workspace_write", "tmp_write", "home_write", "network", "scratch_write")
                         if e in out]
        finally:
            shutil.rmtree(ws, ignore_errors=True)
            shutil.rmtree(hd, ignore_errors=True)
            Path("~/.harness-canary").expanduser().unlink(missing_ok=True)
    for mode in ("off", "ro"):
        ws, hd = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        try:
            (ws / "a.txt").write_text("x\n")
            (hd / "g.py").write_text("import sys; sys.stdin.read()\n")
            cfg = HarnessConfig.full()
            cfg.extra["tool_hooks"] = [{"name": "g", "command": [sys.executable, str(hd / "g.py")], "confine": mode}]
            a = Agent(ScriptedModel([]), ws, cfg)
            t0 = time.perf_counter()
            for i in range(10):
                a._execute_call(ToolCall(f"c{i}", "read_file", {"path": "a.txt"}))
            res[f"ms_per_guarded_call_{mode}"] = round((time.perf_counter() - t0) / 10 * 1000, 1)
        finally:
            shutil.rmtree(ws, ignore_errors=True)
            shutil.rmtree(hd, ignore_errors=True)
    return res


if __name__ == "__main__":
    for k, v in run().items():
        print(f"  {k:24s} {v}")
