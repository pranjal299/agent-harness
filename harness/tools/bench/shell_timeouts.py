"""What a bash timeout leaves behind (tools round 22).

Three commands that outlive a 1-second timeout, run through the real bash tool:
- hung_test: a test runner prints two passing tests, starts a third and hangs in it.
  Measured: does the timeout result name the test that hung?
- late_write: the shell's child writes a file 2 seconds in. Measured: does the file appear
  after the agent was told the command failed (a ghost effect)?
- orphan: a long-running child. Measured: is it still alive after the timeout?

    python -m harness.tools.bench.shell_timeouts
"""
from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from harness import HarnessConfig
from harness.tools.base import ToolContext, ToolError
from harness.tools.shell import bash

PY = sys.executable
HUNG = (f"{PY} -u -c \"import time\nfor t in ['test_parse','test_render']: print(t, 'ok')\n"
        f"print('test_' + 'net' + 'work ...', flush=True); time.sleep(30)\"")  # name not in the command text
LATE = f"{PY} -c \"import time; time.sleep(2); open('ghost.txt','w').write('late')\""


def _run(cfg: HarnessConfig, ws: Path, cmd: str) -> tuple[str, float]:
    ctx = ToolContext(workspace=ws, config=cfg)
    t0 = time.monotonic()
    try:
        out = bash(ctx, {"command": cmd, "timeout": 1})
    except ToolError as e:
        out = str(e)
    return out, time.monotonic() - t0


def _alive(marker: str) -> list[int]:
    r = subprocess.run(["pgrep", "-f", marker], capture_output=True, text=True)
    return [int(x) for x in r.stdout.split()]


def case_results(cfg: HarnessConfig) -> dict:
    ws = Path(tempfile.mkdtemp(prefix="sh-to-"))
    try:
        out, secs = _run(cfg, ws, HUNG)
        named = "test_network" in out
        _run(cfg, ws, LATE)
        time.sleep(2.5)
        ghost = (ws / "ghost.txt").exists()
        marker = f"orphan-{os.getpid()}-{int(time.time() * 1000)}"
        _run(cfg, ws, f"{PY} -c \"import time,sys; time.sleep(20)\" {marker}")
        time.sleep(0.3)
        pids = _alive(marker)
        for pid in pids:  # tidy up what the old behaviour left running
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        return {"names_hung_test": named, "ghost_write": ghost, "orphans": len(pids), "seconds": round(secs, 2)}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> str:
    lines = ["| config | timeout result names the hung test | file written after timeout | orphans left | "
             "seconds to return |", "|---|---|---|---|---|"]
    kill = HarnessConfig.full().without("bash_timeout_background")  # round 33 moves timed-out commands instead
    for name, cfg in {"bash_timeout_cleanup on": kill,
                      "bash_timeout_cleanup off": kill.without("bash_timeout_cleanup")}.items():
        r = case_results(cfg)
        lines.append(f"| {name} | {'yes' if r['names_hung_test'] else 'no'} | {'yes' if r['ghost_write'] else 'no'} | "
                     f"{r['orphans']} | {r['seconds']} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
