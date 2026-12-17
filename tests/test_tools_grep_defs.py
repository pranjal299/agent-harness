import shutil
import tempfile
import unittest
from pathlib import Path

from harness import HarnessConfig
from harness.tools import fs
from harness.tools.base import ToolContext


class DefinitionNameTest(unittest.TestCase):
    def test_patterns(self):
        cases = {
            "def foo(x):": "foo", "    async def bar():": "bar", "class Baz(A):": "Baz", "CONST = 3": "CONST",
            "x: int = 4": "x", "export function qux() {": "qux", "const zap = () =>": "zap",
            "func (s *S) Run() {": "Run", "pub fn go() {": "go", "type Point struct {": "Point",
            "interface Shape {": "Shape",
        }
        for line, name in cases.items():
            self.assertEqual(fs.definition_name(line), name, line)
        for line in ("x == 3", "    y = 3", "return foo(x)", "# def foo():"):
            self.assertIsNone(fs.definition_name(line), line)


class GrepDefsTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        for i in range(12):
            (self.ws / f"a{i:02d}_user.py").write_text("from z_core import parse_config\n" + "parse_config()\n" * 3)
        (self.ws / "z_core.py").write_text("import os\n\n\ndef parse_config(path=None):\n    return {}\n\n\n"
                                           "def parse_config_file(p):\n    return parse_config(p)\n")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def grep(self, cfg=None, **args):
        ctx = ToolContext(workspace=self.ws, config=cfg or HarnessConfig.full())
        return fs.grep(ctx, args)

    def test_definition_shown_first_when_capped(self):
        out = self.grep(pattern=r"\bparse_config\b", max_results=10)
        lines = out.splitlines()
        self.assertEqual(lines[0], "z_core.py:4: def parse_config(path=None):")
        self.assertEqual(sum(1 for ln in lines if ln.startswith(("a", "z"))), 10)  # the cap still holds
        self.assertIn("[1 definition line shown first]", out)
        self.assertIn("more matches not shown", out)

    def test_flag_off_keeps_path_order(self):
        out = self.grep(HarnessConfig.full().without("grep_definitions_first"), pattern=r"\bparse_config\b",
                        max_results=10)
        self.assertNotIn("z_core.py:4", out)
        self.assertNotIn("definition line", out)

    def test_under_cap_unchanged(self):
        on = self.grep(pattern=r"def parse_config")
        off = self.grep(HarnessConfig.full().without("grep_definitions_first"), pattern=r"def parse_config")
        self.assertEqual(on, off)

    def test_exact_name_before_longer_names(self):
        out = self.grep(pattern="parse_config", max_results=10)
        lines = out.splitlines()
        self.assertEqual(lines[0], "z_core.py:4: def parse_config(path=None):")
        self.assertEqual(lines[1], "z_core.py:8: def parse_config_file(p):")
        self.assertIn("[2 definition lines shown first]", out)

    def test_overflow_list_counts_displaced_files(self):
        out = self.grep(pattern=r"\bparse_config\b", max_results=10)
        tail = out.split("more matches not shown, in: ", 1)[1]
        self.assertIn("a09_user.py", tail)  # pushed out by the definition line, so named in the overflow list
        self.assertNotIn("z_core.py (", tail.replace("z_core.py (1)", ""))

    def test_calls_are_not_definitions(self):
        out = self.grep(pattern=r"parse_config\(\)", max_results=5)
        self.assertNotIn("definition line", out)


if __name__ == "__main__":
    unittest.main()
