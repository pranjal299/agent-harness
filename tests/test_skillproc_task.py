"""The skillproc task (ws/context round 47): an oracle with the skill always in view solves it; the preset's
progressive mode loses the loaded skill to clearing and writes from memory; keeping load_skill results fixes it."""
from __future__ import annotations

import unittest

from evals.runner import run_episode
from evals.suite import config_by_name
from evals.tasks.longread import SkillProcTask


class SkillProcTaskTest(unittest.TestCase):
    def test_task_shape(self):
        t = SkillProcTask(3)
        self.assertEqual(len(t.skills()), 5)
        code, off = t.params["service-migration"]
        self.assertIn(f"MIG-CODE={code}", t.skills()["service-migration"]["body"])
        self.assertIn(f"PORT={t.ports[0] + off}", t.expected(0))
        self.assertEqual(len({p for p in t.params.values()}), 5)

    def test_inline_solves(self):
        r = run_episode(SkillProcTask, 1400, config_by_name("recommended|skills_mode=inline"), "mid")
        self.assertTrue(r["success"])
        self.assertEqual(r["task"]["skill_loads"], 0)

    def test_keeping_loaded_skill_needs_one_load(self):
        r = run_episode(SkillProcTask, 1400, config_by_name("recommended|context.clear_skip_tools=load_skill"), "mid")
        self.assertTrue(r["success"])
        self.assertEqual(r["task"]["from_memory"], 0)


if __name__ == "__main__":
    unittest.main()
