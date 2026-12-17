import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import paths
from harness.types import ToolCall

FILES = ["harness/tools/fs.py", "harness/tools/shell.py", "harness/util.py", "docs/README.md",
         "config/app.yaml", "tests/test_fs.py", "scripts/run-all.sh", "harness/tools/patch_apply.py"]


class ScoreTest(unittest.TestCase):
    def best(self, want):
        got = paths.similar_paths(FILES, want, 3)
        return got[0] if got else None

    def test_mistake_kinds(self):
        cases = {
            "harness/fs.py": "harness/tools/fs.py",          # middle directory left out
            "tools/fs.py": "harness/tools/fs.py",            # first directory left out
            "src/harness/tools/fs.py": "harness/tools/fs.py",  # guessed root added
            "harness/tools/shel.py": "harness/tools/shell.py",  # one-letter slip
            "harness/utils.py": "harness/util.py",           # plural
            "config/app.yml": "config/app.yaml",             # extension family
            "docs/readme.md": "docs/README.md",              # case
            "scripts/run_all.sh": "scripts/run-all.sh",      # separator
            "harness/tools/fs": "harness/tools/fs.py",       # extension left off
            "harness/tools/pacth_aply.py": "harness/tools/patch_apply.py",  # two slips
            "lib/fs.py": "harness/tools/fs.py",              # right name, wrong directory
        }
        for want, expect in cases.items():
            self.assertEqual(self.best(want), expect, want)

    def test_new_names_get_nothing(self):
        for want in ("harness/tools/lantern.py", "docs/plan.md", "tests/test_quartz.py", "notes.txt"):
            self.assertEqual(paths.similar_paths(FILES, want), [], want)

    def test_exact_path_is_not_a_suggestion(self):
        self.assertNotIn("harness/util.py", paths.similar_paths(FILES, "harness/util.py"))

    def test_dl(self):
        self.assertEqual(paths._dl("patch_apply", "pacth_aply"), 2)
        self.assertEqual(paths._dl("abc", "abc"), 0)
        self.assertEqual(paths._dl("a", "abcdef"), 3)


class MiddlewareTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        (self.ws / "src" / "app").mkdir(parents=True)
        (self.ws / "src" / "app" / "util.py").write_text("x = 1\n")
        (self.ws / "README.md").write_text("hi\n")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def run_call(self, cfg, name, **args):
        a = Agent(ScriptedModel([]), self.ws, cfg)
        self.agent = a
        _, out, err = a._execute_call(ToolCall(id="c1", name=name, args=args))
        return out, err

    def test_read_miss_names_the_file(self):
        out, err = self.run_call(HarnessConfig.full(), "read_file", path="app/util.py")
        self.assertTrue(err)
        self.assertIn("File not found: app/util.py", out)
        self.assertIn("Did you mean src/app/util.py?", out)
        self.assertEqual(self.agent.stats.get("path_hint_suggested"), 1)

    def test_edit_miss_drops_create_hint(self):
        out, _ = self.run_call(HarnessConfig.full(), "edit_file", path="src/app/utils.py",
                               old_string="x", new_string="y")
        self.assertIn("src/app/util.py", out)
        self.assertNotIn("Use write_file to create", out)
        self.assertIn("Edit the existing file", out)

    def test_miss_with_no_match_unchanged(self):
        out, _ = self.run_call(HarnessConfig.full(), "read_file", path="docs/lantern.md")
        self.assertEqual(out, "Error: File not found: docs/lantern.md\nUse list_dir or grep to find the right path.")

    def test_write_near_duplicate_note(self):
        out, err = self.run_call(HarnessConfig.full(), "write_file", path="src/app/utils.py", content="x = 2\n")
        self.assertFalse(err)
        self.assertIn("[path] Created src/app/utils.py as a new file", out)
        self.assertIn("src/app/util.py", out)

    def test_write_new_file_no_note(self):
        out, _ = self.run_call(HarnessConfig.full(), "write_file", path="src/app/quartz.py", content="x = 2\n")
        self.assertNotIn("[path]", out)

    def test_overwrite_no_note(self):
        out, _ = self.run_call(HarnessConfig.full(), "write_file", path="README.md", content="new\n")
        self.assertNotIn("[path]", out)

    def test_flag_off(self):
        out, _ = self.run_call(HarnessConfig.full().without("missing_path_hints"), "read_file", path="app/util.py")
        self.assertNotIn("Did you mean", out)


if __name__ == "__main__":
    unittest.main()
