"""Background services outlive the harness; scratch jobs do not (tools round 40)."""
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
import unittest
import urllib.request
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import shell
from harness.types import ToolCall

PY = sys.executable
ROOT = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def answers(port: int) -> bool:
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1).read()
        return True
    except OSError:
        return False


def wait_listening(port: int, secs: float = 5.0) -> bool:
    t0 = time.monotonic()
    while time.monotonic() - t0 < secs:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.05)
    return False


def kill_kept(ws: Path) -> None:
    path = ws / ".harness" / "jobs" / "kept.json"
    if path.exists():
        for row in json.loads(path.read_text()):
            try:
                os.killpg(row["pgid"], signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass


@unittest.skipUnless(os.path.isdir("/proc/net"), "needs Linux /proc")
class KeepServicesTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        kill_kept(self.ws)
        shell.stop_background()
        shutil.rmtree(self.ws, ignore_errors=True)

    def bash(self, a, cmd, **kw):
        return str(a._execute_call(ToolCall("c", "bash", {"command": cmd, **kw}))[1])

    def agent(self, on=True):
        cfg = HarnessConfig.full() if on else HarnessConfig.full().without("bash_keep_services")
        return Agent(ScriptedModel([]), self.ws, cfg)

    def kept(self):
        path = self.ws / ".harness" / "jobs" / "kept.json"
        return json.loads(path.read_text()) if path.exists() else []

    def start_server(self, a, port, prefix=""):
        out = self.bash(a, f"{prefix}{PY} -m http.server {port} --bind 127.0.0.1 > srv.log 2>&1 &")
        self.assertTrue(wait_listening(port))
        return out

    def test_listening_ports_found(self):
        a = self.agent()
        port = free_port()
        self.start_server(a, port)
        pgid = a.ctx.__dict__["bash_background"][-1]
        self.assertIn(port, shell.listening_ports(pgid))

    def test_server_kept_scratch_stopped(self):
        a = self.agent()
        port = free_port()
        self.start_server(a, port)
        self.bash(a, "(while true; do echo x >> tick.log; sleep 0.1; done) &")
        stopped, kept = shell.stop_scratch_jobs(a.ctx.__dict__["bash_background"])
        self.assertEqual(stopped, 1)
        self.assertEqual(len(kept), 1)
        self.assertTrue(answers(port))
        rows = self.kept()
        self.assertEqual(rows[0]["why"], f"serves port {port}")
        self.assertEqual(rows[0]["stop"], f"kill -- -{rows[0]['pgid']}")
        size = (self.ws / "tick.log").stat().st_size
        time.sleep(0.3)
        self.assertEqual((self.ws / "tick.log").stat().st_size, size)  # the scratch loop is gone

    def test_nohup_job_kept(self):
        a = self.agent()
        self.bash(a, "nohup sleep 30 > nh.log 2>&1 &")
        _, kept = shell.stop_scratch_jobs(a.ctx.__dict__["bash_background"])
        self.assertEqual([w for _, w in kept], ["started with nohup or disown"])

    def test_flag_off_stops_everything(self):
        a = self.agent(on=False)
        port = free_port()
        self.start_server(a, port)
        stopped, kept = shell.stop_scratch_jobs(a.ctx.__dict__["bash_background"])
        self.assertEqual((stopped, kept), (1, []))
        time.sleep(0.2)
        self.assertFalse(answers(port))

    def test_end_run_jobs(self):
        a = self.agent()
        port = free_port()
        self.start_server(a, port)
        self.bash(a, "sleep 30 &")
        res = shell.end_run_jobs(a.ctx)
        self.assertEqual(res["stopped"], 1)
        self.assertEqual(res["kept"][0]["why"], f"serves port {port}")
        self.assertTrue(all(j["done"] for j in a.ctx.__dict__["bash_jobs"]))

    def test_lifetime_note_said_once(self):
        a = self.agent()
        first = self.bash(a, "sleep 30 &")
        second = self.bash(a, "sleep 30 &")
        self.assertIn("keep running", first)
        self.assertNotIn("keep running", second)
        self.assertNotIn("keep running", self.bash(self.agent(on=False), "sleep 30 &"))

    def test_real_exit_keeps_server(self):
        """The harness process really exits: atexit runs, the server must still answer."""
        port = free_port()
        script = textwrap.dedent(f"""
            import sys, time
            sys.path.insert(0, {str(ROOT)!r})
            from pathlib import Path
            from harness import Agent, HarnessConfig
            from harness.models.scripted import ScriptedModel
            from harness.types import ToolCall
            a = Agent(ScriptedModel([]), Path({str(self.ws)!r}), HarnessConfig.full())
            a._execute_call(ToolCall("c", "bash", {{"command": "{PY} -m http.server {port} --bind 127.0.0.1 > s.log 2>&1 &"}}))
            a._execute_call(ToolCall("c", "bash", {{"command": "(while true; do echo x >> tick.log; sleep 0.1; done) &"}}))
            time.sleep(1)
        """)
        subprocess.run([PY, "-c", script], check=True, timeout=60)
        self.assertTrue(answers(port))
        self.assertEqual(len(self.kept()), 1)
        size = (self.ws / "tick.log").stat().st_size
        time.sleep(0.3)
        self.assertEqual((self.ws / "tick.log").stat().st_size, size)


if __name__ == "__main__":
    unittest.main()
