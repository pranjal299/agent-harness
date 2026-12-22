"""Skills family (evals/tasks/skillrelease.py). Round 32."""
import shutil
import tempfile
import unittest
from pathlib import Path

from evals.runner import run_episode
from evals.suite import EXTRA_FAMILIES, FAMILIES, config_by_name
from evals.tasks.skillrelease import SKILL, SkillReleaseTask


class SkillReleaseTests(unittest.TestCase):
    def test_extra_family_with_eight_skills_one_needed(self):
        self.assertIs(EXTRA_FAMILIES["skillrelease"], SkillReleaseTask)
        self.assertNotIn("skillrelease", FAMILIES)
        self.assertIn("skillproc", EXTRA_FAMILIES)
        t = SkillReleaseTask(0)
        sk = t.skills()
        self.assertEqual(len(sk), 8)
        self.assertIn(t.code, sk[SKILL]["body"])
        self.assertIn(t.approver, sk[SKILL]["body"])
        for name, s in sk.items():  # the code and approver live only in the needed skill
            if name != SKILL:
                self.assertNotIn(t.code, s["body"])
        self.assertTrue(all(t.code not in v and t.approver not in v for v in t.files.values()))

    def test_grader_needs_header_lines_and_signoff(self):
        t = SkillReleaseTask(1)
        ws = Path(tempfile.mkdtemp())
        try:
            (ws / "out").mkdir()
            good = t.expected()
            (ws / "out" / "RELEASE_NOTES.md").write_text("\n".join(good) + "\n")
            self.assertTrue(t.check(ws, None))
            (ws / "out" / "RELEASE_NOTES.md").write_text("\n".join(good[:-1] + ["Signed-off-by: someone"]) + "\n")
            self.assertFalse(t.check(ws, None))
            (ws / "out" / "RELEASE_NOTES.md").write_text("\n".join(["RELEASE X"] + good[1:]) + "\n")
            self.assertFalse(t.check(ws, None))
        finally:
            shutil.rmtree(ws)

    def test_oracle_solves_it_in_every_mode(self):
        for cfg in ("full", "minimal", "recommended", "recommended|skills_mode=inline"):
            self.assertTrue(run_episode(SkillReleaseTask, 0, config_by_name(cfg), "oracle")["success"], cfg)


if __name__ == "__main__":
    unittest.main()
