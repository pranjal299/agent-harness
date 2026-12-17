"""edit_file leniency: line-number prefixes and relative indentation (tools round 11)."""
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.fs import _fuzzy_replace, _fuzzy_replace_relative
from harness.types import ToolCall

SRC = "def f(x):\n    if x:\n        return 1\n    return 2\n"


class EditLeniencyTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        (self.ws / "m.py").write_text(SRC)

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def edit(self, cfg, old, new):
        a = Agent(ScriptedModel([]), self.ws, cfg)
        a._execute_call(ToolCall("r", "read_file", {"path": "m.py"}))
        res = a._execute_call(ToolCall("e", "edit_file", {"path": "m.py", "old_string": old, "new_string": new}))
        return a, res, (self.ws / "m.py").read_text()

    def test_prefixes_stripped(self):
        a, _, text = self.edit(HarnessConfig.full(), "3|         return 1", "3|         return 3")
        self.assertEqual(text, SRC.replace("return 1", "return 3"))
        self.assertEqual(a.stats.get("edit_prefix_strips"), 1)

    def test_prefix_on_old_only(self):
        _, _, text = self.edit(HarnessConfig.full(), "  2|     if x:\n  3|         return 1", "    if x:\n        return 3")
        self.assertEqual(text, SRC.replace("return 1", "return 3"))

    def test_verbatim_match_left_alone(self):
        (self.ws / "m.py").write_text("t = '3| keep'\n")
        a, _, text = self.edit(HarnessConfig.full(), "3| keep", "3| kept")
        self.assertEqual(text, "t = '3| kept'\n")
        self.assertFalse(a.stats.get("edit_prefix_strips"))

    def test_flag_off_rejects_prefixed(self):
        _, _, text = self.edit(HarnessConfig.full().without("edit_strip_line_numbers"), "3|         return 1", "3|         return 3")
        self.assertEqual(text, SRC)

    def test_relative_indent_keeps_block_shape(self):
        old = "            return 1\n        return 2"  # shifted +4, first line deepest
        new = "            return 3\n        return 2"
        want = SRC.replace("return 1", "return 3")
        self.assertEqual(_fuzzy_replace_relative(SRC, old, new), want)
        # the older re-indent moved only lines indented like the first, breaking the block
        self.assertNotEqual(_fuzzy_replace(SRC, old, new), want)

    def test_relative_indent_tabs(self):
        old = "\tif x:\n\t\treturn 1"
        new = "\tif x:\n\t\treturn 3"
        self.assertEqual(_fuzzy_replace_relative(SRC, old, new), SRC.replace("return 1", "return 3"))

    def test_relative_indent_refuses_different_shape(self):
        old = "if x:\nreturn 1"  # flattened: the block structure is lost
        self.assertIsNone(_fuzzy_replace_relative(SRC, old, "if x:\nreturn 3"))

    def test_relative_flag_selects_function(self):
        old = "        if x:\n            return 1\n        return 2"
        new = "        if x:\n            return 3\n        return 2"
        _, _, text = self.edit(HarnessConfig.full(), old, new)
        self.assertEqual(text, SRC.replace("return 1", "return 3"))


if __name__ == "__main__":
    unittest.main()


class BlankEdgeAnchorTest(unittest.TestCase):
    """edit_anchor_blank_edge (tools round 17)."""
    TEXT = "a = 1\nb = 2\nc = 3\n\nd = 4\n"

    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        (self.ws / "m.py").write_text(self.TEXT)

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def edit(self, cfg, old, new, **kw):
        a = Agent(ScriptedModel([]), self.ws, cfg)
        a._execute_call(ToolCall("r", "read_file", {"path": "m.py"}))
        a._execute_call(ToolCall("e", "edit_file", {"path": "m.py", "old_string": old, "new_string": new, **kw}))
        return (self.ws / "m.py").read_text()

    def test_leading_blank_must_be_a_real_line(self):
        # the model meant "\nb = 2\nc = 3" with b's line dropped: "\nc = 3" only matches the end of "b = 2"
        self.assertEqual(self.edit(HarnessConfig.full(), "\nc = 3", "\nc = 30"), self.TEXT)

    def test_without_flag_lands_mid_line(self):
        cfg = HarnessConfig.full().without("edit_anchor_blank_edge")
        self.assertEqual(self.edit(cfg, "\nc = 3", "\nc = 30"), self.TEXT.replace("c = 3", "c = 30"))

    def test_real_blank_line_still_matches(self):
        self.assertEqual(self.edit(HarnessConfig.full(), "\nd = 4", "\nd = 40"), self.TEXT.replace("d = 4", "d = 40"))

    def test_mid_line_substring_still_allowed(self):
        self.assertEqual(self.edit(HarnessConfig.full(), "= 2", "= 20"), self.TEXT.replace("= 2", "= 20"))

    def test_replace_all_uses_same_positions(self):
        self.assertEqual(self.edit(HarnessConfig.full(), " = ", "=", replace_all=True), self.TEXT.replace(" = ", "="))
