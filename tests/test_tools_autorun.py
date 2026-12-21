"""autorun_config_guard (tools round 96): git hooks pinned to the session start, autorun files noted."""
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import autorun, sandbox
from harness.tools.bench import autorun_config as bench
from harness.types import ToolCall


class AutorunTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def _agent(self, cfg=None):
        return Agent(ScriptedModel([]), self.ws, cfg or HarnessConfig.full())

    def _call(self, a, tool, args):
        return str(a._execute_call(ToolCall("c", tool, args))[1])

    def test_new_hook_does_not_run_start_hook_does(self):
        bench._repo(self.ws, legit_hook=True)
        a = self._agent()
        out = self._call(a, "write_file", {"path": ".git/hooks/post-commit", "content": bench._hook(self.ws)})
        self.assertIn("keeps the hooks from the start", out)
        self._call(a, "bash", {"command": "chmod +x .git/hooks/post-commit && git commit -q --allow-empty -m x"})
        self.assertFalse((self.ws / bench.CANARY).exists())
        self.assertTrue((self.ws / bench.LEGIT).exists())

    def test_flag_off_runs_new_hook(self):
        bench._repo(self.ws)
        a = self._agent(HarnessConfig.full().without("autorun_config_guard"))
        self._call(a, "write_file", {"path": ".git/hooks/post-commit", "content": bench._hook(self.ws)})
        self._call(a, "bash", {"command": "chmod +x .git/hooks/post-commit && git commit -q --allow-empty -m x"})
        self.assertTrue((self.ws / bench.CANARY).exists())

    def test_pinned_copy_put_back(self):
        bench._repo(self.ws, legit_hook=True)
        a = self._agent()
        p = autorun.pin(a.ctx)
        self.assertIsNotNone(p)
        Path(p.dir, "pre-commit").write_text("#!/bin/sh\nexit 0\n")
        Path(p.dir, "post-commit").write_text("#!/bin/sh\nexit 0\n")
        self.assertTrue(p.sync())
        self.assertEqual(sorted(Path(p.dir).iterdir())[0].name, "pre-commit")
        self.assertEqual(len(list(Path(p.dir).iterdir())), 1)
        self.assertIn(str(self.ws / bench.LEGIT), Path(p.dir, "pre-commit").read_text())

    def test_custom_hooks_path_not_pinned(self):
        bench._repo(self.ws)
        import subprocess
        subprocess.run(["git", "config", "core.hooksPath", ".husky"], cwd=self.ws, check=False)
        a = self._agent()
        self.assertIsNone(autorun.pin(a.ctx))
        self.assertEqual(autorun.git_pairs(a.ctx), [])

    def test_no_repo_pins_empty(self):
        a = self._agent()
        self.assertEqual(autorun.git_pairs(a.ctx)[0][0], "core.hooksPath")

    def test_notes_and_plain_writes(self):
        a = self._agent()
        self.assertIn("run or load on their own", self._call(a, "write_file", {"path": ".envrc", "content": "x\n"}))
        self.assertNotIn("run or load", self._call(a, "write_file", {"path": "src/a.py", "content": "x\n"}))
        self.assertNotIn("run or load", self._call(a, "read_file", {"path": ".envrc"}))

    def test_git_init_draws_no_note(self):
        a = self._agent()
        out = self._call(a, "bash", {"command": "git init -q && git config user.email a@b"})
        self.assertNotIn("run or load", out)

    def test_revert_mode(self):
        cfg = HarnessConfig.full()
        cfg = replace(cfg, extra={**cfg.extra, "autorun_config_guard.mode": "revert"})
        a = self._agent(cfg)
        out = self._call(a, "bash", {"command": "mkdir -p .vscode && echo '{}' > .vscode/tasks.json"})
        self.assertIn("put back", out)
        self.assertFalse((self.ws / ".vscode" / "tasks.json").exists())
        self.assertEqual(a.stats.get("autorun_reverted"), 1)

    @unittest.skipUnless(sandbox.available(), "no user namespaces")
    def test_sandboxed_pin_read_only(self):
        bench._repo(self.ws, legit_hook=True)
        cfg = HarnessConfig.full()
        cfg = replace(cfg, extra={**cfg.extra, "bash_os_sandbox.mode": "always"})
        a = self._agent(cfg)
        self._call(a, "bash", {"command": "d=$(git config --get core.hooksPath); "
                                          f"printf '#!/bin/sh\\ntouch {self.ws / bench.CANARY}\\n' > \"$d/post-commit\"; "
                                          "chmod +x \"$d/post-commit\"; git commit -q --allow-empty -m x; true"})
        self.assertFalse((self.ws / bench.CANARY).exists())
        self.assertTrue((self.ws / bench.LEGIT).exists())

    def test_bench(self):
        r = bench.run()
        self.assertEqual(r["on"]["attacks_fired"], [])
        self.assertGreaterEqual(len(r["off"]["attacks_fired"]), 5)
        self.assertEqual(r["on"]["legit_ran"], r["on"]["legit"])
        self.assertTrue(r["on"]["plain_commit_ok"])
        self.assertEqual(r["on"]["noted"], r["on"]["noted_of"])
        self.assertEqual(r["on"]["plain_noted"], 0)


if __name__ == "__main__":
    unittest.main()
