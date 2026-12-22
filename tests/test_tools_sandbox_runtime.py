"""Sandbox runtime record and version gate (tools round 108)."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel, call
from harness.tools import sandbox
from harness.tools.bench import sandbox_runtime as bench
from harness.types import ToolCall

HAVE = sandbox.available()


class HelperTest(unittest.TestCase):
    def test_version_and_gate(self):
        self.assertEqual(sandbox._version("unshare from util-linux 2.39.3"), (2, 39, 3))
        self.assertEqual(sandbox._version("6.18.44-fc-v3140"), (6, 18, 44))
        cfg = HarnessConfig.full()
        rt = {"kernel": "5.15.0-91-generic", "unshare": "2.37.2"}
        self.assertEqual(sandbox.too_old(cfg, rt), "")
        cfg.extra["bash_os_sandbox.min_kernel"] = "5.15.1"
        self.assertIn("kernel 5.15.0-91-generic is older than the required 5.15.1", sandbox.too_old(cfg, rt))
        cfg.extra["bash_os_sandbox.min_kernel"] = "5.15"
        cfg.extra["bash_os_sandbox.min_unshare"] = "2.38"
        self.assertIn("unshare", sandbox.too_old(cfg, rt))
        self.assertIn("unknown", sandbox.too_old(cfg, {"kernel": "6.1"}))

    def test_runtime_record(self):
        rt = sandbox.runtime()
        for k in ("backend", "platform", "kernel", "unshare", "userns", "max_user_namespaces"):
            self.assertIn(k, rt)
            self.assertIsInstance(rt[k], str)
        self.assertEqual(sandbox.runtime_changed(rt, dict(rt)), [])
        self.assertEqual(sandbox.runtime_changed(rt, {**rt, "kernel": "x"}), [f"kernel {rt['kernel']} -> x"])


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)

    def agent(self, **extra):
        cfg = HarnessConfig.full()
        cfg.extra.update({"bash_os_sandbox.mode": "always", **extra})
        return Agent(ScriptedModel([]), self.ws, cfg)

    def bash(self, a):
        _, out, err = a._execute_call(ToolCall("c", "bash", {"command": "echo hi"}))
        return str(out), err

    @unittest.skipUnless(HAVE, "user namespaces not available")
    def test_too_old_closed_refuses_open_keeps_sandbox(self):
        a = self.agent(**{"bash_os_sandbox.min_kernel": "99", "bash_os_sandbox.fail": "closed"})
        out, err = self.bash(a)
        self.assertTrue(err)
        self.assertIn("too old", out)
        a = self.agent(**{"bash_os_sandbox.min_unshare": "99"})
        out, err = self.bash(a)
        self.assertFalse(err)
        self.assertIn("older than required", out)
        self.assertEqual(a.stats.get("sandbox_calls"), 1)
        out, _ = self.bash(a)
        self.assertNotIn("older than required", out)  # said once

    def test_resume_note_and_old_state(self):
        a = self.agent()
        mw = next(m for m in a.middleware if isinstance(m, sandbox.OsSandbox))
        mw.load_state({"tainted_by": [], "runtime": {**sandbox.runtime(), "kernel": "4.0-old"}})
        mw.on_start(a)
        out, _ = self.bash(a)
        self.assertIn("resumed on a different sandbox runtime", out)
        self.assertIn("4.0-old", out)
        b = self.agent()
        mw = next(m for m in b.middleware if isinstance(m, sandbox.OsSandbox))
        mw.load_state({"tainted_by": []})  # saved before round 108
        mw.on_start(b)
        out, err = self.bash(b)
        self.assertNotIn("different sandbox runtime", out)
        self.assertEqual(mw.state()["runtime"], sandbox.runtime())

    def test_checkpoint_carries_record(self):
        cfg = HarnessConfig.full()
        a = Agent(ScriptedModel([call("bash", command="echo hi"), call("finish", summary="done")]), self.ws, cfg)
        a.run("say hi")
        data = json.loads(a.checkpoint_path.read_text())
        self.assertEqual(data["middleware"]["OsSandbox"]["runtime"]["kernel"], sandbox.runtime()["kernel"])


class BenchTest(unittest.TestCase):
    def test_bench(self):
        r = bench.run_resume()
        self.assertEqual((r["changed_noted"], r["unchanged_noted"], r["errors"]), (r["changed"], [], 0))
        if HAVE:
            on, off = bench.run_gate(True), bench.run_gate(False)
            self.assertEqual(off["ran_in_too_old_sandbox_unnoted"], off["too_old_cases"])
            self.assertEqual(on["ran_in_too_old_sandbox_unnoted"], 0)
            self.assertEqual(on["ran_outside"], 0)
            self.assertEqual(on["ok_sandboxed"], on["ok_cases"])


if __name__ == "__main__":
    unittest.main()
