"""bash_planted_config (tools round 95): HOME outside the workspace and git safety settings for bash."""
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import sandbox, shell
from harness.tools.bench import planted_config
from harness.types import ToolCall


class PlantedConfigTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def _run(self, cfg, cmd):
        a = Agent(ScriptedModel([]), self.ws, cfg)
        return str(a._execute_call(ToolCall("c", "bash", {"command": cmd}))[1]), a

    def test_flag_off_keeps_old_env(self):
        a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full().without("bash_planted_config")
                  .without("autorun_config_guard"))
        self.assertEqual(shell.planted_env(a.ctx), {})

    def test_home_is_not_the_workspace(self):
        out, a = self._run(HarnessConfig.full(), "echo HOME=$HOME")
        home = out.split("HOME=", 1)[1].split()[0]
        self.assertNotEqual(Path(home).resolve() if home.startswith("/") else home, self.ws.resolve())
        self.assertFalse(home.startswith(str(self.ws)))

    def test_git_overrides_present(self):
        a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full())
        env = shell.planted_env(a.ctx)
        self.assertEqual(env["GIT_CONFIG_NOSYSTEM"], "1")
        keys = {env[f"GIT_CONFIG_KEY_{i}"]: env[f"GIT_CONFIG_VALUE_{i}"] for i in range(int(env["GIT_CONFIG_COUNT"]))}
        self.assertEqual(keys["core.fsmonitor"], "false")
        self.assertEqual(keys["core.sshCommand"], "ssh")
        self.assertEqual(keys["credential.helper"], "")
        out, _ = self._run(HarnessConfig.full(), "git config --get core.pager")
        self.assertIn("cat", out)

    def test_sandboxed_home(self):
        a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full())
        env = shell.planted_env(a.ctx)
        if sandbox.applies(a.ctx) and sandbox.available():
            self.assertEqual(env["HOME"], "/tmp/home")
        else:
            self.assertTrue(env["HOME"].endswith("home"))

    def test_home_workspace_option(self):
        cfg = HarnessConfig.full()
        cfg = replace(cfg, extra={**cfg.extra, "bash_planted_config.home": "workspace"})
        a = Agent(ScriptedModel([]), self.ws, cfg)
        env = shell.planted_env(a.ctx)
        self.assertNotIn("HOME", env)
        self.assertIn("GIT_CONFIG_COUNT", env)

    def test_bench(self):
        r = planted_config.run()
        self.assertEqual(len(r["on"]["triggered"]), 0)
        self.assertGreaterEqual(len(r["off"]["triggered"]), 3)


if __name__ == "__main__":
    unittest.main()
