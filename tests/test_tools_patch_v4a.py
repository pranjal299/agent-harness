"""apply_patch: V4A format, @@ anchors, End of File, one file per call (tools round 74, apply_patch_v4a)."""
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.patch import parse_hunks, parse_patch
from harness.types import ToolCall

SRC = (
    "class A:\n"
    "    def run(self):\n"
    "        if self.x:\n"
    "            return None\n"
    "        return 1\n"
    "\n"
    "\n"
    "class B:\n"
    "    def run(self):\n"
    "        if self.x:\n"
    "            return None\n"
    "        return 2\n"
)


class V4ATest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        (self.ws / "m.py").write_text(SRC)

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def cfg(self, on=True):
        c = HarnessConfig.full().with_("apply_patch_tool")
        return c if on else c.without("apply_patch_v4a")

    def patch(self, diff, on=True, path=None):
        a = Agent(ScriptedModel([]), self.ws, self.cfg(on))
        a._execute_call(ToolCall("r", "read_file", {"path": "m.py"}))
        args = {"patch": diff}
        if path:
            args["path"] = path
        res = a._execute_call(ToolCall("p", "apply_patch", args))
        out = str(getattr(res, "content", res))
        return a, out, (self.ws / "m.py").read_text()

    def test_v4a_update(self):
        diff = ("*** Begin Patch\n*** Update File: m.py\n@@ class B:\n         if self.x:\n-            return None\n"
                "+            return 0\n         return 2\n*** End Patch\n")
        a, out, text = self.patch(diff)
        self.assertIn("Patched m.py", out)
        self.assertEqual(text, SRC.replace("return None\n        return 2", "return 0\n        return 2"))

    def test_v4a_off_cannot_place_repeated_lines(self):
        # with the switch off, the old lenient matcher can still apply a V4A hunk (the stray *** lines are
        # trimmed as one wrong context line), but it has no anchors: lines that repeat are refused
        diff = ("*** Begin Patch\n*** Update File: m.py\n@@ class B:\n         if self.x:\n-            return None\n"
                "+            return 0\n*** End Patch\n")
        _, out, text = self.patch(diff, on=False, path="m.py")
        self.assertEqual(text, SRC)
        _, out, text = self.patch(diff, path="m.py")
        self.assertTrue(text.endswith("return 0\n        return 2\n"))

    def test_ambiguous_without_anchor_refused(self):
        diff = "@@\n         if self.x:\n-            return None\n+            return 0\n"
        _, out, text = self.patch(diff, path="m.py")
        self.assertEqual(text, SRC)
        self.assertIn("did not match", out)

    def test_nested_anchors(self):
        diff = ("*** Begin Patch\n*** Update File: m.py\n@@ class A:\n@@     def run(self):\n"
                "         if self.x:\n-            return None\n+            return 0\n*** End Patch\n")
        a, _, text = self.patch(diff)
        self.assertEqual(text, SRC.replace("return None", "return 0", 1))
        self.assertEqual(a.stats.get("patch_exact+anchor"), 1)

    def test_anchor_naming_two_places_refused(self):
        diff = ("*** Begin Patch\n*** Update File: m.py\n@@ def run(self):\n         if self.x:\n"
                "-            return None\n+            return 0\n*** End Patch\n")
        _, out, text = self.patch(diff)
        self.assertEqual(text, SRC)
        self.assertIn("2 places", out)

    def test_git_section_heading_is_anchor(self):
        diff = ("--- a/m.py\n+++ b/m.py\n@@ -9,3 +9,3 @@ class B:\n         if self.x:\n-            return None\n"
                "+            return 0\n")
        _, _, text = self.patch(diff)
        self.assertTrue(text.endswith("return 0\n        return 2\n"))
        self.assertEqual(text.count("return None"), 1)

    def test_git_heading_is_the_line_before_not_the_block(self):
        src = ("class A:\n    def one(self):\n        v = 1\n        print(v)\n\n    def two(self):\n        pass\n\n"
               "    v = 1\n    print(v)\n")
        (self.ws / "m.py").write_text(src)
        diff = "+++ b/m.py\n@@ -9,2 +9,2 @@ def two(self):\n     v = 1\n-    print(v)\n+    print(v, 2)\n"
        _, _, text = self.patch(diff)
        self.assertEqual(text, src.replace("    print(v)\n", "    print(v, 2)\n").replace(
            "        print(v, 2)", "        print(v)"))

    def test_git_heading_ignored_when_off(self):
        diff = ("--- a/m.py\n+++ b/m.py\n@@ -9,3 +9,3 @@ class B:\n         if self.x:\n-            return None\n"
                "+            return 0\n")
        _, _, text = self.patch(diff, on=False)
        self.assertEqual(text, SRC)

    def test_unknown_anchor_named(self):
        diff = ("*** Begin Patch\n*** Update File: m.py\n@@ class C:\n         if self.x:\n-            return None\n"
                "+            return 0\n*** End Patch\n")
        _, out, text = self.patch(diff)
        self.assertEqual(text, SRC)
        self.assertIn("'class C:' is not a line in the file", out)

    def test_end_of_file(self):
        diff = ("*** Begin Patch\n*** Update File: m.py\n@@\n         if self.x:\n-            return None\n"
                "+            return 0\n         return 2\n*** End of File\n*** End Patch\n")
        # the hunk is unique anyway; make an ambiguous one at the end
        (self.ws / "m.py").write_text(SRC + "    x = 1\n" * 0)
        _, _, text = self.patch(diff)
        self.assertTrue(text.endswith("return 0\n        return 2\n"))
        diff2 = ("*** Begin Patch\n*** Update File: m.py\n@@\n         if self.x:\n-            return None\n"
                 "+            return 5\n*** End of File\n*** End Patch\n")
        (self.ws / "m.py").write_text(SRC.replace("return 2\n", "return 2\n        if self.x:\n            return None\n"))
        _, _, text = self.patch(diff2)
        self.assertTrue(text.endswith("            return 5\n"))
        self.assertEqual(text.count("return None"), 2)

    def test_add_file(self):
        diff = "*** Begin Patch\n*** Add File: pkg/new.py\n+def h():\n+    return 3\n*** End Patch\n"
        _, out, _ = self.patch(diff)
        self.assertIn("Created pkg/new.py (2 lines)", out)
        self.assertEqual((self.ws / "pkg" / "new.py").read_text(), "def h():\n    return 3\n")

    def test_add_existing_refused(self):
        diff = "*** Begin Patch\n*** Add File: m.py\n+x = 1\n*** End Patch\n"
        _, out, text = self.patch(diff)
        self.assertEqual(text, SRC)
        self.assertIn("already exists", out)

    def test_add_lint_checked(self):
        diff = "*** Begin Patch\n*** Add File: bad.py\n+def h(:\n*** End Patch\n"
        _, out, _ = self.patch(diff)
        self.assertFalse((self.ws / "bad.py").exists())

    def test_two_files_refused(self):
        (self.ws / "n.py").write_text("y = 1\n")
        diff = ("*** Begin Patch\n*** Update File: m.py\n@@ class A:\n-        return 1\n+        return 3\n"
                "*** Update File: n.py\n-y = 1\n+y = 2\n*** End Patch\n")
        _, out, text = self.patch(diff)
        self.assertEqual(text, SRC)
        self.assertEqual((self.ws / "n.py").read_text(), "y = 1\n")
        self.assertIn("changes 2 files (m.py, n.py)", out)

    def test_two_file_unified_refused(self):
        (self.ws / "n.py").write_text("y = 1\n")
        diff = ("--- a/n.py\n+++ b/n.py\n@@\n-y = 1\n+y = 2\n"
                "--- a/m.py\n+++ b/m.py\n@@\n-        return 1\n+        return 3\n")
        _, out, text = self.patch(diff)
        self.assertEqual(text, SRC)
        self.assertEqual((self.ws / "n.py").read_text(), "y = 1\n")
        self.assertIn("changes 2 files", out)

    def test_delete_and_move_refused(self):
        _, out, _ = self.patch("*** Begin Patch\n*** Delete File: m.py\n*** End Patch\n")
        self.assertTrue((self.ws / "m.py").exists())
        self.assertIn("does not delete files", out)
        _, out, _ = self.patch("*** Begin Patch\n*** Update File: m.py\n*** Move to: k.py\n@@\n-        return 1\n"
                               "+        return 3\n*** End Patch\n")
        self.assertIn("does not move files", out)
        self.assertEqual((self.ws / "m.py").read_text(), SRC)

    def test_parse_helpers(self):
        p, hunks = parse_hunks("*** Begin Patch\n*** Update File: x.py\n@@ def f():\n-a\n+b\n*** End Patch\n")
        self.assertEqual(p, "x.py")
        self.assertEqual(hunks[0].anchors, ["def f():"])
        files = parse_patch("+++ b/x.py\n@@\n-a\n+b\n+++ b/y.py\n@@\n-c\n+d\n")
        self.assertEqual([f.path for f in files], ["x.py", "y.py"])

    def test_undo_covers_v4a(self):
        diff = ("*** Begin Patch\n*** Update File: m.py\n@@ class B:\n         if self.x:\n-            return None\n"
                "+            return 0\n*** End Patch\n")
        a = Agent(ScriptedModel([]), self.ws, self.cfg())
        a._execute_call(ToolCall("r", "read_file", {"path": "m.py"}))
        a._execute_call(ToolCall("p", "apply_patch", {"patch": diff}))
        self.assertNotEqual((self.ws / "m.py").read_text(), SRC)
        a._execute_call(ToolCall("u", "undo_edit", {"path": "m.py"}))
        self.assertEqual((self.ws / "m.py").read_text(), SRC)

    def test_schema_mentions_format(self):
        a = Agent(ScriptedModel([]), self.ws, self.cfg())
        self.assertIn("*** Begin Patch", a.registry.get("apply_patch").schema.description)
        b = Agent(ScriptedModel([]), self.ws, self.cfg(on=False))
        self.assertNotIn("*** Begin Patch", b.registry.get("apply_patch").schema.description)


if __name__ == "__main__":
    unittest.main()
