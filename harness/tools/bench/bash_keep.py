"""Background services outlive the harness; scratch jobs do not (tools round 40).

Each scenario runs the agent's bash calls in a child Python process that then exits for real (so the
harness's exit handler runs), and a grader checks the world afterwards, as Terminal-Bench does. With
bash_keep_services off, every background job is killed at exit (the behaviour before this round).

- server:      `python -m http.server PORT &`; grader: the port answers
- worker:      `nohup python worker.py &` (appends a line every 0.1s); grader: the file keeps growing
- fg server:   `python -m http.server PORT` with timeout 2, moved to the background on timeout; grader: answers
- scratch:     `(while true; do echo x >> tick.log; sleep 0.1; done) &`; grader: the loop has stopped
- slow test:   `sleep 30; echo done` with timeout 1, moved to the background; grader: it has stopped

    python -m harness.tools.bench.bash_keep
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.request
from pathlib import Path

PY = sys.executable
ROOT = Path(__file__).resolve().parents[3]
WORKER = "import time\nwhile True:\n    open('work.log', 'a').write('x\\n'); time.sleep(0.1)\n"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _answers(port: int) -> bool:
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1).read()
        return True
    except OSError:
        return False


def _growing(path: Path) -> bool:
    a = path.stat().st_size if path.exists() else -1
    time.sleep(0.4)
    b = path.stat().st_size if path.exists() else -1
    return b > a


def _run_child(ws: Path, on: bool, calls: list[dict]) -> None:
    cfg = "HarnessConfig.full()" if on else "HarnessConfig.full().without('bash_keep_services')"
    script = textwrap.dedent(f"""
        import sys, time
        sys.path.insert(0, {str(ROOT)!r})
        from pathlib import Path
        from harness import Agent, HarnessConfig
        from harness.models.scripted import ScriptedModel
        from harness.types import ToolCall
        a = Agent(ScriptedModel([]), Path({str(ws)!r}), {cfg})
        for args in {calls!r}:
            a._execute_call(ToolCall("c", "bash", args))
        time.sleep(1.0)
    """)
    subprocess.run([PY, "-c", script], check=True, timeout=120, cwd=ws)


def _cleanup(ws: Path, pattern: str) -> None:
    path = ws / ".harness" / "jobs" / "kept.json"
    if path.exists():
        for row in json.loads(path.read_text()):
            try:
                os.killpg(row["pgid"], signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
    subprocess.run(["pkill", "-f", pattern], check=False)


def scenario(name: str, on: bool) -> tuple[bool, int]:
    """(grader passed, jobs recorded as kept)."""
    ws = Path(tempfile.mkdtemp())
    port = _free_port()
    try:
        if name == "server":
            _run_child(ws, on, [{"command": f"{PY} -m http.server {port} --bind 127.0.0.1 > s.log 2>&1 &"}])
            ok, pattern = _answers(port), f"http.server {port}"
        elif name == "worker":
            (ws / "worker.py").write_text(WORKER)
            _run_child(ws, on, [{"command": f"nohup {PY} worker.py > w.log 2>&1 &"}])
            ok, pattern = _growing(ws / "work.log"), "worker.py"
        elif name == "fg server":
            _run_child(ws, on, [{"command": f"{PY} -m http.server {port} --bind 127.0.0.1", "timeout": 2}])
            ok, pattern = _answers(port), f"http.server {port}"
        elif name == "scratch":
            _run_child(ws, on, [{"command": "(while true; do echo x >> tick.log; sleep 0.1; done) &"}])
            ok, pattern = not _growing(ws / "tick.log"), "tick.log"
        else:  # slow test
            _run_child(ws, on, [{"command": "sleep 31; echo done", "timeout": 1}])
            ok, pattern = subprocess.run(["pgrep", "-f", "sleep 31"], capture_output=True).returncode != 0, "sleep 31"
        kept_path = ws / ".harness" / "jobs" / "kept.json"
        kept = len(json.loads(kept_path.read_text())) if kept_path.exists() else 0
        _cleanup(ws, pattern)
        return ok, kept
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> None:
    names = ["server", "worker", "fg server", "scratch", "slow test"]
    total = {False: 0, True: 0}
    print(f"{'scenario':<11} {'off':<16} {'on':<16}")
    for n in names:
        row = []
        for on in (False, True):
            ok, kept = scenario(n, on)
            total[on] += ok
            row.append(f"{'pass' if ok else 'FAIL'} (kept {kept})")
        print(f"{n:<11} {row[0]:<16} {row[1]:<16}")
    print(f"graders passed: off {total[False]}/{len(names)}, on {total[True]}/{len(names)}")


if __name__ == "__main__":
    main()
