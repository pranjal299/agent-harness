"""undo_edit: restore a file to its text before the harness's last edit (tools round 68)."""
import itertools
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel
from harness.tools import undo as u
from harness.types import ToolCall

_ids = itertools.count()


class HistoryTest(unittest.TestCase):
    def test_depth_and_bytes(self):
        h = u.History(depth=2, max_bytes=100)
        for i in range(4):
            h.push("a", f"v{i}", f"v{i + 1}", "edit_file", i)
        self.assertEqual([e[0] for e in h.stacks["a"]], ["v2", "v3"])
        h.push("b", "x" * 60, "y" * 60, "write_file", 9)  # over the byte cap: oldest go first
        self.assertLessEqual(h._size(), 120)
        self.assertNotIn("a", h.stacks)


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)
        (self.ws / "m.py").write_text("def f():\n    return 1\n")

    def agent(self, cfg=None):
        return Agent(ScriptedModel([]), self.ws, cfg or HarnessConfig.full(), clock=SimClock())

    def call(self, a, name, **args):
        return a._execute_call(ToolCall(f"u{next(_ids)}", name, args))

    def test_listed_from_start_and_stable(self):
        a = self.agent()
        before = [s.name for s in a._visible_tools()]
        self.assertIn("undo_edit", before)
        self.call(a, "read_file", path="m.py")
        _, out, err = self.call(a, "edit_file", path="m.py", old_string="return 1", new_string="return 2")
        self.assertFalse(err, out)
        self.assertEqual([s.name for s in a._visible_tools()], before)  # no mid-run change: cache stays warm

    def test_undo_steps(self):
        a = self.agent()
        self.call(a, "read_file", path="m.py")
        self.call(a, "edit_file", path="m.py", old_string="return 1", new_string="return 2")
        self.call(a, "edit_file", path="m.py", old_string="return 2", new_string="return 3")
        _, out, err = self.call(a, "undo_edit", path="m.py")
        self.assertFalse(err, out)
        self.assertIn("return 2", (self.ws / "m.py").read_text())
        self.assertIn("1 earlier edit can still be undone", out)
        _, out, err = self.call(a, "undo_edit", path="m.py")
        self.assertIn("return 1", (self.ws / "m.py").read_text())
        _, out, err = self.call(a, "undo_edit", path="m.py")
        self.assertTrue(err)
        self.assertIn("No harness edit", out)
        # the file can be edited again right away: the stale-file guard knows its current text
        _, out, err = self.call(a, "edit_file", path="m.py", old_string="return 1", new_string="return 5")
        self.assertFalse(err, out)

    def test_undo_two_at_once_and_bad_steps(self):
        a = self.agent()
        self.call(a, "read_file", path="m.py")
        self.call(a, "edit_file", path="m.py", old_string="return 1", new_string="return 2")
        self.call(a, "edit_file", path="m.py", old_string="return 2", new_string="return 3")
        _, out, err = self.call(a, "undo_edit", path="m.py", steps=3)
        self.assertTrue(err)
        self.assertIn("between 1 and 2", out)
        _, out, err = self.call(a, "undo_edit", path="m.py", steps=2)
        self.assertEqual((self.ws / "m.py").read_text(), "def f():\n    return 1\n")

    def test_created_file_deleted(self):
        a = self.agent()
        self.call(a, "write_file", path="new.txt", content="hello\n")
        _, out, err = self.call(a, "undo_edit", path="new.txt")
        self.assertFalse(err, out)
        self.assertFalse((self.ws / "new.txt").exists())
        self.assertIn("deleted it", out)

    def test_refuses_after_outside_change_unless_forced(self):
        a = self.agent()
        self.call(a, "read_file", path="m.py")
        self.call(a, "edit_file", path="m.py", old_string="return 1", new_string="return 2")
        (self.ws / "m.py").write_text("def f():\n    return 99\n")
        _, out, err = self.call(a, "undo_edit", path="m.py")
        self.assertTrue(err)
        self.assertIn("changed since", out)
        _, out, err = self.call(a, "undo_edit", path="m.py", force=True)
        self.assertFalse(err, out)
        self.assertIn("return 1", (self.ws / "m.py").read_text())

    def test_failed_edit_not_recorded(self):
        a = self.agent()
        self.call(a, "read_file", path="m.py")
        _, out, err = self.call(a, "edit_file", path="m.py", old_string="nope", new_string="x")
        self.assertTrue(err)
        _, out, err = self.call(a, "undo_edit", path="m.py")
        self.assertTrue(err)

    def test_offer_on_problem_note(self):
        a = self.agent()
        mw = next(m for m in a.middleware if isinstance(m, u.EditUndo))
        call = ToolCall("x1", "edit_file", {"path": "m.py", "old_string": "return 1", "new_string": "return 2"})
        mw.before_tool(a, call)
        (self.ws / "m.py").write_text("def f():\n    return 2\n")
        out = mw.after_tool(a, call, "Edited m.py\n[diagnostics] m.py:2 undefined name", False)
        self.assertIn("undo_edit(path='m.py')", out)
        self.assertIsNone(mw.after_tool(a, ToolCall("x2", "read_file", {}), "x", False))

    def test_state_round_trip(self):
        a = self.agent()
        self.call(a, "read_file", path="m.py")
        self.call(a, "edit_file", path="m.py", old_string="return 1", new_string="return 2")
        mw = next(m for m in a.middleware if isinstance(m, u.EditUndo))
        b = self.agent()
        mw2 = next(m for m in b.middleware if isinstance(m, u.EditUndo))
        mw2.load_state(mw.state())
        _, out, err = self.call(b, "undo_edit", path="m.py")
        self.assertFalse(err, out)
        self.assertIn("return 1", (self.ws / "m.py").read_text())

    def test_flag_off(self):
        a = self.agent(HarnessConfig.full().without("edit_undo"))
        self.call(a, "read_file", path="m.py")
        self.call(a, "edit_file", path="m.py", old_string="return 1", new_string="return 2")
        self.assertIsNone(a.registry.get("undo_edit"))


if __name__ == "__main__":
    unittest.main()
