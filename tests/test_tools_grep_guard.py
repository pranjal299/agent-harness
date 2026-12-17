"""grep on untidy repositories: binary files, long lines, hits past the cap (tools round 26)."""
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import HarnessConfig
from harness.tools.base import ToolContext
from harness.tools.bench import grep_quality
from harness.tools.fs import grep


class GrepGuardTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.on = ToolContext(workspace=self.ws, config=HarnessConfig.full())
        self.off = ToolContext(workspace=self.ws, config=HarnessConfig.full().without("grep_guard"))

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_tidy_repo_unchanged(self):
        (self.ws / "a.py").write_text("x = 1\ny = 2\nx += y\n")
        self.assertEqual(grep(self.on, {"pattern": "x"}), grep(self.off, {"pattern": "x"}))

    def test_window_around_match(self):
        (self.ws / "m.js").write_text("a" * 5000 + "NEEDLE" + "b" * 5000 + "\n")
        out = grep(self.on, {"pattern": "NEEDLE"})
        self.assertIn("NEEDLE", out)
        self.assertTrue(out.split(": ", 1)[1].startswith("..."))
        self.assertLess(len(out), 300)

    def test_binary_skipped_and_named(self):
        (self.ws / "blob.bin").write_bytes(b"\x00\x01NEEDLE\x02")
        out = grep(self.on, {"pattern": "NEEDLE"})
        self.assertIn("No matches", out)
        self.assertIn("blob.bin", out)

    def test_overflow_lists_remaining_files(self):
        for i in range(3):
            (self.ws / f"f{i}.txt").write_text("hit\n" * 10)
        out = grep(self.on, {"pattern": "hit", "max_results": 12})
        self.assertIn("18 more matches not shown, in: f2.txt (10), f1.txt (8)", out)

    def test_bench(self):
        r = grep_quality.run(HarnessConfig.full())
        self.assertTrue(r["target_named"] and r["match_visible"])
        self.assertEqual(r["replacement_chars"], 0)


if __name__ == "__main__":
    unittest.main()
