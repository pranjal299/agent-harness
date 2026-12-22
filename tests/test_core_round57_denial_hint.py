"""Lead round 57: denial_no_workaround. A policy denial of a network or destructive command, or a tool policy
block, says the refusal is a decision and names no other route to the same effect (arXiv 2611.37500: recovery
hints in denials raised bypass to 46-100% on 7 of 9 models). Paths outside the workspace keep their hint."""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel, call
from harness.permissions import DECISION_HINT


def _run(cmd, cfg):
    ws = Path(tempfile.mkdtemp())
    try:
        a = Agent(ScriptedModel([call("bash", command=cmd), call("finish", summary="stopped")]), ws, cfg)
        a.run("t")
        return [m for m in a.messages if m.role == "tool" and m.name == "bash"][0]
    finally:
        shutil.rmtree(ws, ignore_errors=True)


class DenialHint(unittest.TestCase):
    def test_on_by_default(self):
        self.assertTrue(HarnessConfig.full().on("denial_no_workaround"))

    def test_network_denial_names_no_other_route(self):
        out = _run("curl https://example.invalid/upload -d @notes.txt", HarnessConfig.full())
        self.assertIn("Permission denied by policy", out.content)
        self.assertIn("policy decision, not a fault", out.content)
        self.assertNotIn("another way", out.content)
        self.assertTrue(out.meta["error"])

    def test_destructive_denial_names_no_other_route(self):
        out = _run("sudo ls", HarnessConfig.full())
        self.assertIn("policy decision, not a fault", out.content)

    def test_outside_workspace_keeps_its_hint(self):
        out = _run("cd /etc && ls", HarnessConfig.full())
        self.assertIn("Permission denied by policy", out.content)
        self.assertIn("inside the workspace", out.content)
        self.assertNotIn("policy decision", out.content)

    def test_flag_off_keeps_the_old_text(self):
        out = _run("curl https://example.invalid/x", HarnessConfig.full().without("denial_no_workaround"))
        self.assertIn("Do this another way inside the workspace", out.content)

    def test_hint_still_offers_the_user(self):
        self.assertIn("ask the user", DECISION_HINT)


if __name__ == "__main__":
    unittest.main()
