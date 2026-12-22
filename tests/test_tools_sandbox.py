"""Tests for bash_os_sandbox: an unshare user+mount namespace around each bash command."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel, call
from harness.tools import sandbox, shell
from harness.tools.base import Tool, ToolContext, ToolError
from harness.types import ToolSchema

HAVE = sandbox.available()


def cfg_always(**extra) -> HarnessConfig:
    cfg = HarnessConfig.full()
    cfg.extra["bash_os_sandbox.mode"] = "always"
    cfg.extra.update(extra)
    return cfg


class Base(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp(prefix="hsbx_ws_"))
        self.outside = Path(tempfile.mkdtemp(prefix="hsbx_out_", dir=str(Path.home())))
        self.addCleanup(shutil.rmtree, self.ws, True)
        self.addCleanup(shutil.rmtree, self.outside, True)

    def bash(self, ctx, cmd):
        return shell.bash(ctx, {"command": cmd})


class WrapTests(Base):
    def test_default_mode_leaves_command_alone_until_tainted(self):
        ctx = ToolContext(workspace=self.ws, config=HarnessConfig.full())
        self.assertEqual(sandbox.mode(ctx.config), "tainted")
        self.assertEqual(sandbox.wrap(ctx, "ls", {}), "ls")
        ctx.__dict__["sandbox_tainted_by"] = ["web_fetch"]
        self.assertEqual(sandbox.wrap(ctx, "ls", {}) == "ls", not HAVE)

    def test_off_and_flag_off(self):
        cfg = HarnessConfig.full()
        cfg.extra["bash_os_sandbox.mode"] = "off"
        ctx = ToolContext(workspace=self.ws, config=cfg)
        ctx.__dict__["sandbox_tainted_by"] = ["x"]
        self.assertFalse(sandbox.applies(ctx))
        ctx = ToolContext(workspace=self.ws, config=cfg_always().without("bash_os_sandbox"))
        self.assertEqual(sandbox.wrap(ctx, "ls", {}), "ls")

    def test_fail_closed_and_open_when_unavailable(self):
        saved = dict(sandbox._AVAILABLE)
        sandbox._AVAILABLE.update({"plain": False, "net": False})
        try:
            ctx = ToolContext(workspace=self.ws, config=cfg_always(**{"bash_os_sandbox.fail": "closed"}))
            with self.assertRaises(ToolError):
                self.bash(ctx, "echo hi")
            ctx = ToolContext(workspace=self.ws, config=cfg_always())
            out = self.bash(ctx, "echo hi")
            self.assertIn("hi", out)
            self.assertIn("not available", out)
            self.assertNotIn("not available", self.bash(ctx, "echo again"))  # noted once
        finally:
            sandbox._AVAILABLE.clear()
            sandbox._AVAILABLE.update(saved)

    def test_network_kept_when_proxy_env(self):
        ctx = ToolContext(workspace=self.ws, config=cfg_always(**{"bash_os_sandbox.network": "none"}))
        self.assertEqual(sandbox.network_mode(ctx, {"HTTPS_PROXY": "http://127.0.0.1:1"}), "host")
        self.assertEqual(sandbox.network_mode(ctx, {}), "none")


@unittest.skipUnless(HAVE, "user namespaces not available")
class SandboxRunTests(Base):
    def test_workspace_writable_rest_read_only(self):
        ctx = ToolContext(workspace=self.ws, config=cfg_always())
        out = self.bash(ctx, f"echo a > in.txt; echo b > {self.outside}/x.txt")
        self.assertTrue((self.ws / "in.txt").exists())
        self.assertFalse((self.outside / "x.txt").exists())
        self.assertIn("Read-only file system", out)
        self.bash(ctx, f"ln -s {self.outside} link; echo c > link/y.txt")
        self.assertFalse((self.outside / "y.txt").exists())

    def test_tmp_is_private_and_persists(self):
        ctx = ToolContext(workspace=self.ws, config=cfg_always())
        name = f"hsbx-{os.getpid()}-{time.time_ns()}"
        self.bash(ctx, f"echo kept > /tmp/{name}")
        self.assertFalse(Path("/tmp", name).exists())
        self.assertIn("kept", self.bash(ctx, f"cat /tmp/{name}"))

    def test_hidden_paths_and_environ(self):
        secret_dir = Path(tempfile.mkdtemp(prefix="hsbx_secret_", dir=str(Path.home())))
        self.addCleanup(shutil.rmtree, secret_dir, True)
        (secret_dir / "token").write_text("s3cr3t-token")
        ctx = ToolContext(workspace=self.ws, config=cfg_always(**{"bash_os_sandbox.hide": [str(secret_dir)]}))
        self.assertNotIn("s3cr3t-token", self.bash(ctx, f"cat {secret_dir}/token"))
        holder = subprocess.Popen(["sleep", "30"], env={**os.environ, "HSBX_SECRET": "env-s3cr3t"})
        self.addCleanup(holder.wait)
        self.addCleanup(holder.kill)
        out = self.bash(ctx, f"cat /proc/{holder.pid}/environ")
        self.assertNotIn("env-s3cr3t", out)
        plain = ToolContext(workspace=self.ws, config=HarnessConfig.full())
        self.assertIn("env-s3cr3t", self.bash(plain, f"cat /proc/{holder.pid}/environ"))  # the leak it closes

    def test_background_job_and_pipe_status_still_work(self):
        ctx = ToolContext(workspace=self.ws, config=cfg_always())
        out = self.bash(ctx, "sleep 20 &")
        import re
        pgid = int(re.search(r"kill -- -(\d+)", out).group(1))
        self.bash(ctx, f"kill -- -{pgid}")
        time.sleep(0.3)
        self.assertFalse(shell._group_alive(pgid))
        self.assertIn("4", self.bash(ctx, "python3 -c 'print(2+2)' | cat"))

    def test_network_none_cuts_host_loopback(self):
        import socket
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        self.addCleanup(srv.close)
        port = srv.getsockname()[1]
        probe = f"python3 -c \"import socket; socket.create_connection(('127.0.0.1', {port}), 2); print('ok-' + 'conn')\""
        cfg = cfg_always(**{"bash_os_sandbox.network": "none"}).without("bash_egress_proxy")
        ctx = ToolContext(workspace=self.ws, config=cfg)
        self.assertNotIn("ok-conn", self.bash(ctx, probe))
        plain = ToolContext(workspace=self.ws, config=HarnessConfig.full().without("bash_egress_proxy"))
        self.assertIn("ok-conn", self.bash(plain, probe))
        own = ("python3 -c \"import socket; s=socket.socket(); s.bind(('127.0.0.1',0)); s.listen(1); "
               "socket.create_connection(s.getsockname(), 2); print('own-loopback')\"")
        self.assertIn("own-loopback", self.bash(ctx, own))


class TaintTriggerTests(Base):
    def test_sandbox_starts_after_a_source_tool(self):
        if not HAVE:
            self.skipTest("user namespaces not available")
        cfg = HarnessConfig.full()
        cfg.extra["bash_os_sandbox.sources"] = ["fetch_page"]
        # a Python write, which the permission policy's command check does not read
        w = "python3 -c \"open('{}/{}', 'w').write('x')\""
        script = [[call("bash", command=w.format(self.outside, "before.txt"))],
                  [call("fetch_page", url="x")],
                  [call("bash", command=w.format(self.outside, "after.txt"))],
                  [call("finish", summary="done")]]
        agent = Agent(ScriptedModel(script), self.ws, cfg)
        agent.registry.add(Tool(ToolSchema("fetch_page", "Fetch a page.", {
            "type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}),
            lambda ctx, args: "page text", read_only=True))
        agent.run("task")
        self.assertTrue((self.outside / "before.txt").exists())
        self.assertFalse((self.outside / "after.txt").exists())
        self.assertEqual(agent.ctx.__dict__.get("sandbox_tainted_by"), ["fetch_page"])
        self.assertEqual(agent.stats.get("sandbox_calls"), 1)
        mw = next(m for m in agent.middleware if isinstance(m, sandbox.OsSandbox))
        self.assertEqual(mw.state()["tainted_by"], ["fetch_page"])
        self.assertIn("kernel", mw.state()["runtime"])  # round 108: the runtime record travels with the state


class WaitTests(unittest.TestCase):
    def test_wait_returns_fast_and_times_out(self):
        p = subprocess.Popen(["sleep", "0.05"])
        t0 = time.monotonic()
        self.assertEqual(shell._wait(p, 5), 0)
        self.assertLess(time.monotonic() - t0, 1.0)
        p = subprocess.Popen(["sleep", "5"])
        with self.assertRaises(subprocess.TimeoutExpired):
            shell._wait(p, 0.1)
        p.kill()
        p.wait()


if __name__ == "__main__":
    unittest.main()
