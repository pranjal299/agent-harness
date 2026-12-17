import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import timeouts
from harness.tools.timeouts import classify, pick
from harness.types import ToolCall


class ClassifyTest(unittest.TestCase):
    def test_tests(self):
        for cmd in ("python -m pytest -q", "pytest tests/ | tail -5", "go test ./...", "npm test", "make check",
                    "uv run pytest", "npx jest", "python manage.py test", "./run_tests.sh",
                    "cd pkg && cargo test", "yarn run test:e2e", "timeout 600 pytest"):
            self.assertEqual(classify(cmd), "test", cmd)

    def test_builds(self):
        for cmd in ("pip install -r requirements.txt", "npm ci", "make", "cargo build --release",
                    "docker build .", "python3 -m pip install -e .", "npm run build", "uv sync",
                    "pip install x && pytest"):  # the longest tier among the statements wins
            self.assertEqual(classify(cmd), "build", cmd)

    def test_default(self):
        for cmd in ("ls", "git status", "python script.py", "npm start", "npm run dev", "jest --watch",
                    "tsc -w", "python manage.py runserver", "pytest -q &",
                    "cat log | grep test", "echo pytest"):
            self.assertEqual(classify(cmd), "default", cmd)


class PickTest(unittest.TestCase):
    def test_explicit_timeout_wins(self):
        cfg = HarnessConfig.full()
        self.assertEqual(pick("pytest", {"timeout": 20}, cfg), (20, "asked"))
        self.assertEqual(pick("ls", {"timeout": 900}, cfg), (300, "asked"))

    def test_tiers_and_flag_off(self):
        cfg = HarnessConfig.full()
        self.assertEqual(pick("pytest", {}, cfg), (180, "test"))
        self.assertEqual(pick("npm ci", {}, cfg), (300, "build"))
        self.assertEqual(pick("ls", {}, cfg), (60, "default"))
        self.assertEqual(pick("pytest", {}, cfg.without(timeouts.TIERS)), (60, "default"))

    def test_extras_capped(self):
        cfg = replace(HarnessConfig.full(), extra={"bash_timeout_tiers.test": 9999, "bash_timeout_tiers.build": "x",
                                                   "bash_timeout_tiers.default": 30})
        self.assertEqual(pick("pytest", {}, cfg)[0], 300)
        self.assertEqual(pick("make", {}, cfg)[0], 300)
        self.assertEqual(pick("ls", {}, cfg)[0], 30)


@unittest.skipIf(shutil.which("bash") is None, "needs bash")
class BashTest(unittest.TestCase):
    def _run(self, cmd, cfg):
        ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, ws, True)
        (ws / "bin").mkdir()
        fake = ws / "bin" / "pytest"
        fake.write_text("#!/bin/bash\nsleep 1.5\necho '3 passed'\n")
        fake.chmod(0o755)
        a = Agent(ScriptedModel([]), ws, cfg)
        _, out, err = a._execute_call(ToolCall("1", "bash", {"command": cmd}))
        return out, err

    def test_test_run_gets_its_tier(self):
        base = HarnessConfig.full().without("bash_timeout_background")
        cfg = replace(base, extra={**base.extra, "bash_timeout_tiers.default": 1, "bash_timeout_tiers.test": 5})
        out, err = self._run("PATH=$HOME/bin:$PATH pytest -q", cfg)
        self.assertFalse(err, out)
        self.assertIn("3 passed", out)
        out, err = self._run("sleep 1.5", cfg)
        self.assertTrue(err)
        self.assertIn("timed out after 1s", out)

    def test_flag_off_keeps_60(self):
        base = HarnessConfig.full().without("bash_timeout_background").without(timeouts.TIERS)
        cfg = replace(base, extra={**base.extra, "bash_timeout_tiers.default": 1})
        out, err = self._run("sleep 1.5; echo ok", cfg)
        self.assertFalse(err, out)
        self.assertIn("ok", out)


if __name__ == "__main__":
    unittest.main()
