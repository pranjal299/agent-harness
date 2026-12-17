"""apply_patch: unified-diff edits with lenient hunk matching (tools round 16)."""
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.patch import apply_hunk, parse_hunks
from harness.types import ToolCall

SRC = (
    "def f(x):\n"
    "    if x:\n"
    "        return 1\n"
    "    return 2\n"
    "\n"
    "\n"
    "def g(y):\n"
    "    return y * 2\n"
)


class PatchTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        (self.ws / "m.py").write_text(SRC)

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def cfg(self, **extra):
        c = HarnessConfig.full().with_("apply_patch_tool")
        c.extra.update(extra)
        return c

    def patch(self, diff, cfg=None, path="m.py"):
        a = Agent(ScriptedModel([]), self.ws, cfg or self.cfg())
        a._execute_call(ToolCall("r", "read_file", {"path": "m.py"}))
        args = {"patch": diff}
        if path:
            args["path"] = path
        res = a._execute_call(ToolCall("p", "apply_patch", args))
        return a, res, (self.ws / "m.py").read_text()

    def test_exact_hunk(self):
        a, _, text = self.patch("@@ -1,4 +1,4 @@\n def f(x):\n     if x:\n-        return 1\n+        return 3\n")
        self.assertEqual(text, SRC.replace("return 1", "return 3"))
        self.assertEqual(a.stats.get("patch_exact"), 1)

    def test_wrong_line_numbers_ignored(self):
        _, _, text = self.patch("@@ -40,2 +40,2 @@\n def g(y):\n-    return y * 2\n+    return y * 3\n")
        self.assertEqual(text, SRC.replace("y * 2", "y * 3"))

    def test_context_missing_leading_space(self):
        _, _, text = self.patch("@@\n    if x:\n-        return 1\n+        return 3\n")
        self.assertEqual(text, SRC.replace("return 1", "return 3"))

    def test_indent_off(self):
        a, _, text = self.patch("@@\n   if x:\n-      return 1\n+      return 3\n")
        self.assertEqual(text, SRC.replace("return 1", "return 3"))
        self.assertEqual(a.stats.get("patch_whitespace"), 1)

    def test_one_wrong_context_line(self):
        a, _, text = self.patch("@@\n def f(x):\n     if x:\n-        return 1\n+        return 3\n     return 99\n")
        self.assertEqual(text, SRC.replace("return 1", "return 3"))
        self.assertEqual(a.stats.get("patch_trimmed"), 1)

    def test_hunks_all_or_nothing(self):
        diff = ("@@\n def f(x):\n     if x:\n-        return 1\n+        return 3\n"
                "@@\n def g(y):\n-    return y * 7\n+    return y * 3\n")
        _, res, text = self.patch(diff)
        self.assertEqual(text, SRC)
        self.assertIn("nothing was changed", str(res.content) if hasattr(res, "content") else str(res))

    def test_two_hunks(self):
        diff = ("@@\n     if x:\n-        return 1\n+        return 3\n"
                "@@\n def g(y):\n-    return y * 2\n+    return y * 3\n")
        _, _, text = self.patch(diff)
        self.assertEqual(text, SRC.replace("return 1", "return 3").replace("y * 2", "y * 3"))

    def test_path_from_header(self):
        _, _, text = self.patch("--- a/m.py\n+++ b/m.py\n@@\n def g(y):\n-    return y * 2\n+    return y * 3\n", path=None)
        self.assertEqual(text, SRC.replace("y * 2", "y * 3"))

    def test_missing_minus_line_rejected(self):
        # the model forgot a '-' line: the old side no longer exists anywhere, so nothing changes
        _, _, text = self.patch("@@\n def f(x):\n     if x:\n+        return 3\n     return 2\n")
        self.assertEqual(text, SRC)

    def test_strict_mode(self):
        _, _, text = self.patch("@@\n   if x:\n-      return 1\n+      return 3\n", cfg=self.cfg(**{"apply_patch.strict": True}))
        self.assertEqual(text, SRC)

    def test_flag_off_no_tool(self):
        a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full())
        self.assertIsNone(a.registry.get("apply_patch"))
        self.assertIsNotNone(Agent(ScriptedModel([]), self.ws, self.cfg()).registry.get("apply_patch"))

    def test_parse(self):
        path, hunks = parse_hunks("+++ b/x.py\n@@ -1 +1 @@\n a\n-b\n+c\n@@\n only context\n")
        self.assertEqual(path, "x.py")
        self.assertEqual(len(hunks), 1)  # a hunk with no changes is dropped

    def test_apply_hunk_lookalike_ambiguous(self):
        text = "x = 1\ny = 2\nx = 1\ny = 2\n"
        _, h = parse_hunks("@@\n x = 1\n-y = 2\n+y = 3\n")
        out, _ = apply_hunk(text, h[0])
        self.assertIsNone(out)  # two places match: refuse rather than guess


if __name__ == "__main__":
    unittest.main()
