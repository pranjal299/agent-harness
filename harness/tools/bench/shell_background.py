"""Starting a background server from the bash tool (tools round 23).

The common agent move: `python -m http.server 8000 &` then query it. The job keeps the shell's
stdout open, so a tool that reads output pipes to the end waits for the whole timeout. Steps, all
through the real bash tool with a 5-second timeout:
  1. start a local HTTP server in the background, sleep 1s, print "up"
  2. fetch a page from it
Measured: seconds step 1 takes, whether it reports success, whether step 2 reaches the server,
and whether the server is still running once the harness's cleanup has run.

    python -m harness.tools.bench.shell_background
"""
from __future__ import annotations

import shutil
import socket
import sys
import tempfile
import time
from pathlib import Path

from harness import HarnessConfig
from harness.tools import shell
from harness.tools.base import ToolContext, ToolError

PY = sys.executable


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _call(ctx, cmd, timeout=5) -> tuple[bool, str, float]:
    t0 = time.monotonic()
    try:
        return True, shell.bash(ctx, {"command": cmd, "timeout": timeout}), time.monotonic() - t0
    except ToolError as e:
        return False, str(e), time.monotonic() - t0


def episode(cfg: HarnessConfig) -> dict:
    ws = Path(tempfile.mkdtemp(prefix="sh-bg-"))
    port = _free_port()
    ctx = ToolContext(workspace=ws, config=cfg)
    try:
        (ws / "index.html").write_text("hello from the server")
        ok1, out1, secs = _call(ctx, f"{PY} -m http.server {port} --bind 127.0.0.1 & sleep 1; echo up")
        ok2, out2, _ = _call(ctx, f"{PY} -c \"import urllib.request as u; "
                                  f"print(u.urlopen('http://127.0.0.1:{port}/index.html', timeout=2).read().decode())\"")
        reached = ok2 and "hello from the server" in out2
        shell.stop_background(ctx.__dict__.get("bash_background", []))
        time.sleep(0.2)
        with socket.socket() as s:
            still_up = s.connect_ex(("127.0.0.1", port)) == 0
        if still_up:  # the old behaviour leaves an orphan; tidy it so later runs are clean
            _call(ctx, f"pkill -f 'http.server {port}'")
        return {"start_ok": ok1 and "up" in out1, "start_seconds": round(secs, 1), "reached": reached,
                "left_running": still_up, "said_background": "background job still running" in out1}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


CONFIGS = {
    "both on (default)": HarnessConfig.full(),
    "timeout cleanup only": HarnessConfig.full().without("bash_background_ok"),
    "both off (before round 22)": HarnessConfig.full().without("bash_background_ok", "bash_timeout_cleanup"),
}


def main() -> str:
    lines = ["| config | step 1 succeeds | step 1 seconds | step 2 reaches server | server left running after cleanup |",
             "|---|---|---|---|---|"]
    for name, cfg in CONFIGS.items():
        r = episode(cfg)
        lines.append(f"| {name} | {'yes' if r['start_ok'] else 'no (timeout)'} | {r['start_seconds']} | "
                     f"{'yes' if r['reached'] else 'no'} | {'yes' if r['left_running'] else 'no'} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(main())
