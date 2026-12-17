"""read_file binary detection and long-line cutting (tools round 24)."""
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import HarnessConfig
from harness.tools.base import ToolContext
from harness.tools.bench import read_guard
from harness.tools.fs import MAX_LINE, read_file


class ReadGuardTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.on = ToolContext(workspace=self.ws, config=HarnessConfig.full())
        self.off = ToolContext(workspace=self.ws, config=HarnessConfig.full().without("read_file_guard"))

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_binary_reported_by_type(self):
        (self.ws / "a.pdf").write_bytes(b"%PDF-1.7\n\x00\x01\x02" * 100)
        out = read_file(self.on, {"path": "a.pdf"})
        self.assertIn("is a PDF (1200 bytes), not text", out)
        (self.ws / "b.dat").write_bytes(b"\x00\x01abc")
        self.assertIn("is a binary file", read_file(self.on, {"path": "b.dat"}))

    def test_utf8_text_is_not_binary(self):
        (self.ws / "u.txt").write_text("héllo wörld ✓\n")
        self.assertIn("héllo wörld ✓", read_file(self.on, {"path": "u.txt"}))

    def test_long_line_cut_with_recipe(self):
        (self.ws / "m.js").write_text("short\n" + "y" * (MAX_LINE + 500) + "\nend\n")
        out = read_file(self.on, {"path": "m.js"})
        self.assertIn("[... 500 more characters on this line", out)
        self.assertIn(f"sed -n '2p' m.js | cut -c{MAX_LINE + 1}-", out)
        self.assertIn("3| end", out)
        self.assertNotIn("y" * (MAX_LINE + 1), out)

    def test_long_line_cut_without_read_window(self):
        cfg = replace(HarnessConfig.full(), read_window=False)
        (self.ws / "m.js").write_text("z" * (MAX_LINE + 10) + "\n")
        out = read_file(ToolContext(workspace=self.ws, config=cfg), {"path": "m.js"})
        self.assertIn("[... 10 more characters", out)

    def test_ordinary_file_identical(self):
        (self.ws / "a.py").write_text("x = 1\n" * 50)
        self.assertEqual(read_file(self.on, {"path": "a.py"}), read_file(self.off, {"path": "a.py"}))

    def test_edit_still_allowed_after_guarded_read(self):
        from harness.tools.fs import edit_file
        (self.ws / "m.js").write_text("a=1;" + "b" * (MAX_LINE * 2) + "\n")
        read_file(self.on, {"path": "m.js"})
        edit_file(self.on, {"path": "m.js", "old_string": "a=1;", "new_string": "a=2;"})
        self.assertTrue((self.ws / "m.js").read_text().startswith("a=2;"))

    def test_bench_through_agent(self):
        on = read_guard.read_all(HarnessConfig.full())
        off = read_guard.read_all(HarnessConfig.full().without("read_file_guard"))
        self.assertTrue(on["bundle.min.js"]["visible"])
        # Since the lead's round 5 core fix, the plain cap keeps part of a long line too,
        # so the guard's gain on minified files is tokens, not visibility.
        self.assertTrue(off["bundle.min.js"]["visible"])
        self.assertLess(on["bundle.min.js"]["tokens"], off["bundle.min.js"]["tokens"] / 2)
        self.assertTrue(on["data.json"]["visible"])
        self.assertEqual(on["logo.png"]["replacement_chars"], 0)
        self.assertLess(on["logo.png"]["tokens"], 100)


if __name__ == "__main__":
    unittest.main()
