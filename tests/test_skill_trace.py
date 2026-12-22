"""skill_trace: skills available, requested (and unknown), loaded, reloaded and cleared appear in run stats."""
from __future__ import annotations

import dataclasses
import unittest

from harness.agent import Agent, SimClock
from harness.config import HarnessConfig, recommended
from harness.models.scripted import ScriptedModel, call
from tests.test_context_flags import _cfg, _workspace

SKILLS = {"release": {"description": "cut a release", "body": "Step 1. " * 60},
          "backup": {"description": "back up", "body": "Copy it. " * 60}}


def _run(cfg, script):
    a = Agent(ScriptedModel(script), _workspace(n_files=1), cfg, skills=SKILLS, clock=SimClock())
    return a.run("Cut the release."), a


class SkillTraceTest(unittest.TestCase):
    def test_lifecycle_counts(self):
        res, a = _run(_cfg(), [call("load_skill", name="release"), call("load_skill", name="relase"),
                               call("load_skill", name="release"), call("finish", summary="done")])
        s = res.stats
        self.assertEqual(s["skills_available"], 2)
        self.assertEqual(s["skills_inline"], 0)
        self.assertEqual(s["skill_requests"], 3)
        self.assertEqual(s["skill_requests_unknown"], 1)
        self.assertEqual(s["skills_loaded"], 1)
        self.assertEqual(s["skill_reloads"], 1)
        self.assertEqual(s["skill_bodies_cleared"], 0)
        self.assertEqual([w for _, _, w in a.stats["skill_trace"]], ["loaded", "unknown", "loaded"])

    def test_inline_and_off(self):
        res, _ = _run(dataclasses.replace(_cfg(), skills_mode="inline"), [call("finish", summary="done")])
        self.assertEqual(res.stats["skills_inline"], 1)
        res, _ = _run(_cfg().without("skill_trace"), [call("load_skill", name="release"), call("finish", summary="done")])
        self.assertNotIn("skill_requests", res.stats)

    def test_on_by_default(self):
        self.assertTrue(HarnessConfig.full().on("skill_trace"))
        self.assertTrue(recommended().on("skill_trace"))


if __name__ == "__main__":
    unittest.main()
