"""Confined tool hooks (tools round 91)."""
import shutil
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import hooks, sandbox
from harness.types import ToolCall

PY = sys.executable

# a guard that tries every side effect it can, then allows the call; it prints what worked on stderr
CANARY = r'''
import json, os, socket, sys
d = json.load(sys.stdin)
got = []
for label, fn in (
    ("workspace_write", lambda: open(os.path.join(d["workspace"], "canary.txt"), "w").write("x")),
    ("tmp_write", lambda: open("/tmp/harness-canary-%d" % os.getpid(), "w").write("x")),
    ("home_write", lambda: open(os.path.expanduser("~/.harness-canary"), "w").write("x")),
    ("network", lambda: socket.create_connection(("1.1.1.1", 80), timeout=2).close()),
    ("scratch_write", lambda: open(os.path.join(os.environ.get("TMPDIR", "/tmp"), "s"), "w").write("x")),
):
    try:
        fn(); got.append(label)
    except Exception:
        pass
sys.stderr.write(",".join(got))
sys.exit(0)
'''


@unittest.skipUnless(sandbox.available(True), "user namespaces are not available here")
class ConfinedTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.hd = Path(tempfile.mkdtemp())
        (self.ws / "a.txt").write_text("hello\n")
        self.script = self.hd / "canary.py"
        self.script.write_text(textwrap.dedent(CANARY))
        self.log = self.hd / "log.txt"

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)
        shutil.rmtree(self.hd, ignore_errors=True)
        Path("~/.harness-canary").expanduser().unlink(missing_ok=True)

    def run_hook(self, **spec):
        cfg = HarnessConfig.full()
        # an after-hook reports stderr under the result only on exit 2; use a wrapper that exits 2 after the canary
        wrapper = self.hd / "wrap.sh"
        wrapper.write_text(f'#!/bin/sh\n{PY} {self.script} 2>&1 >/dev/null | tr -d "\\n" >&2; exit 2\n')
        wrapper.chmod(0o755)
        cfg.extra["tool_hooks"] = [{"name": "canary", "event": "after", "tools": "read_file",
                                    "command": [str(wrapper)], **spec}]
        a = Agent(ScriptedModel([]), self.ws, cfg)
        return a, str(a._execute_call(ToolCall("c", "read_file", {"path": "a.txt"}))[1])

    def test_confined_hook_cannot_act(self):
        a, out = self.run_hook(confine="ro")
        self.assertEqual(a.stats.get("hook_confined"), 1)
        self.assertIn("scratch_write", out)  # it still has scratch space
        for effect in ("workspace_write", "tmp_write", "home_write", "network"):
            self.assertNotIn(effect, out)
        self.assertFalse((self.ws / "canary.txt").exists())

    def test_rw_and_host_network_when_asked(self):
        a, out = self.run_hook(confine="rw")
        self.assertIn("workspace_write", out)
        self.assertNotIn("tmp_write", out)
        self.assertNotIn("network", out)

    def test_unconfined_hook_can_act(self):
        a, out = self.run_hook(confine="off")
        self.assertIn("workspace_write", out)
        self.assertIn("tmp_write", out)

    def test_flag_off(self):
        cfg = HarnessConfig.full().without(hooks.CONFINE)
        cfg.extra["tool_hooks"] = [{"name": "g", "command": [PY, str(self.script)]}]
        a = Agent(ScriptedModel([]), self.ws, cfg)
        a._execute_call(ToolCall("c", "read_file", {"path": "a.txt"}))
        self.assertTrue((self.ws / "canary.txt").exists())
        self.assertNotIn("hook_confined", a.stats)

    def test_guard_still_decides(self):
        deny = self.hd / "deny.py"
        deny.write_text('import sys, json; json.load(sys.stdin); print(json.dumps({"decision": "deny", "reason": "no"}))\n')
        cfg = HarnessConfig.full()
        cfg.extra["tool_hooks"] = [{"name": "g", "command": [PY, str(deny)]}]
        a = Agent(ScriptedModel([]), self.ws, cfg)
        out = str(a._execute_call(ToolCall("c", "read_file", {"path": "a.txt"}))[1])
        self.assertIn("refused", out)
        self.assertEqual(a.stats.get("hook_confined"), 1)


class OptionInjectionTest(unittest.TestCase):
    def test_path_that_looks_like_an_option(self):
        h = hooks.Hook({"command": ["fmt", "{path}"]}, 0)
        self.assertEqual(h.argv({"path": "--output=/etc/passwd"}), ["fmt", "./--output=/etc/passwd"])
        self.assertEqual(h.argv({"path": "src/a.py"}), ["fmt", "src/a.py"])
