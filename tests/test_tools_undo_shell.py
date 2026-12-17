"""undo_edit with no path: put back the files the last bash command changed (tools round 69)."""
import itertools
import os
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


class ShellUndoTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)
        (self.ws / "a.py").write_text("x = 1\n")
        (self.ws / "b.txt").write_text("keep\n")

    def agent(self, cfg=None):
        return Agent(ScriptedModel([]), self.ws, cfg or HarnessConfig.full(), clock=SimClock())

    def call(self, a, name, **args):
        return a._execute_call(ToolCall(f"s{next(_ids)}", name, args))

    def bash(self, a, cmd):
        _, out, err = self.call(a, "bash", command=cmd)
        return out

    def schema(self, a):
        return next(s for s in a._visible_tools() if s.name == "undo_edit")

    def test_schema_follows_flag(self):
        on = self.schema(self.agent())
        self.assertEqual(on.parameters.get("required"), [])
        self.assertIn("bash", on.description)
        self.assertNotIn("Not for bash", on.description)
        off = self.schema(self.agent(HarnessConfig.full().without(u.SHELL)))
        self.assertEqual(off.parameters.get("required"), ["path"])
        self.assertIn("Not for bash changes", off.description)

    def test_restores_changed_deleted_and_created(self):
        a = self.agent()
        self.bash(a, "sed -i 's/1/2/' a.py && mkdir -p new/d && echo n > new/d/c.txt && rm b.txt")
        _, out, err = self.call(a, "undo_edit")
        self.assertFalse(err, out)
        self.assertEqual((self.ws / "a.py").read_text(), "x = 1\n")
        self.assertEqual((self.ws / "b.txt").read_text(), "keep\n")
        self.assertFalse((self.ws / "new").exists())  # the directory made only for the file goes too
        self.assertIn("restored a.py, b.txt", out)
        self.assertIn("deleted new/d/c.txt", out)
        self.assertEqual(a.stats["edit_undos_shell"], 1)
        # the restored file counts as read, so the next edit is not refused as stale
        _, out, err = self.call(a, "edit_file", path="a.py", old_string="x = 1", new_string="x = 3")
        self.assertFalse(err, out)

    def test_steps_two(self):
        a = self.agent()
        self.bash(a, "echo one >> b.txt")
        self.bash(a, "echo two >> b.txt && echo z > z.txt")
        _, out, err = self.call(a, "undo_edit", steps=3)
        self.assertTrue(err)
        self.assertIn("2 bash commands can be undone", out)
        _, out, err = self.call(a, "undo_edit", steps=2)
        self.assertFalse(err, out)
        self.assertEqual((self.ws / "b.txt").read_text(), "keep\n")
        self.assertFalse((self.ws / "z.txt").exists())

    def test_refuses_after_later_change_unless_forced(self):
        a = self.agent()
        self.bash(a, "echo y = 2 >> a.py")
        self.call(a, "read_file", path="a.py")
        self.call(a, "edit_file", path="a.py", old_string="x = 1", new_string="x = 9")
        (self.ws / "b.txt").write_text("edited by someone\n")  # not touched by the command: stays
        _, out, err = self.call(a, "undo_edit")
        self.assertTrue(err)
        self.assertIn("a.py changed after that command ran", out)
        _, out, err = self.call(a, "undo_edit", force=True)
        self.assertFalse(err, out)
        self.assertEqual((self.ws / "a.py").read_text(), "x = 1\n")
        self.assertEqual((self.ws / "b.txt").read_text(), "edited by someone\n")

    def test_offer_only_on_failure_or_delete(self):
        a = self.agent()
        self.assertNotIn("[harness]", self.bash(a, "echo more >> b.txt"))
        self.assertNotIn("[harness]", self.bash(a, "ls"))  # no change: nothing recorded
        self.assertEqual(len(next(m for m in a.middleware if isinstance(m, u.EditUndo)).runs), 1)
        self.assertIn("undo_edit() with no path", self.bash(a, "echo bad >> a.py; exit 2"))
        self.assertIn("deleted b.txt", self.bash(a, "rm b.txt"))

    def test_workspace_git_untouched(self):
        subprocess.run(["git", "init", "-q"], cwd=self.ws, check=True)
        before = sorted(p.name for p in (self.ws / ".git").rglob("*"))
        a = self.agent()
        self.bash(a, "echo n > n.txt")
        self.assertEqual(sorted(p.name for p in (self.ws / ".git").rglob("*")), before)
        self.assertTrue((self.ws / ".harness" / "shadow" / "HEAD").exists())
        _, out, err = self.call(a, "undo_edit")
        self.assertFalse(err, out)
        self.assertNotIn(".harness", out)
        self.assertNotIn(".git", out)

    def test_mode_and_symlink(self):
        (self.ws / "run.sh").write_text("echo hi\n")
        os.chmod(self.ws / "run.sh", 0o755)
        os.symlink("b.txt", self.ws / "link")
        a = self.agent()
        self.bash(a, "rm run.sh link")
        _, out, err = self.call(a, "undo_edit")
        self.assertFalse(err, out)
        self.assertTrue(os.access(self.ws / "run.sh", os.X_OK))
        self.assertTrue((self.ws / "link").is_symlink())
        self.assertEqual(os.readlink(self.ws / "link"), "b.txt")

    def test_state_round_trip(self):
        a = self.agent()
        self.bash(a, "rm b.txt")
        mw = next(m for m in a.middleware if isinstance(m, u.EditUndo))
        saved = mw.state()
        b = self.agent()
        mw2 = next(m for m in b.middleware if isinstance(m, u.EditUndo))
        mw2.load_state(saved)
        _, out, err = self.call(b, "undo_edit")
        self.assertFalse(err, out)
        self.assertTrue((self.ws / "b.txt").exists())

    def test_broken_store_turns_off_quietly(self):
        a = self.agent()
        mw = next(m for m in a.middleware if isinstance(m, u.EditUndo))
        mw._shadow(a).broken = "git not found"
        out = self.bash(a, "rm b.txt")
        self.assertNotIn("[harness]", out)
        self.assertEqual(a.stats.get("edit_undo_shell_off"), "git not found")
        _, out, err = self.call(a, "undo_edit")
        self.assertTrue(err)

    def test_flag_off(self):
        a = self.agent(HarnessConfig.full().without(u.SHELL))
        self.bash(a, "rm b.txt")
        self.assertFalse((self.ws / ".harness" / "shadow").exists())
        self.assertNotIn("edit_undo_snapshots", a.stats)

    def test_two_agents_two_indexes(self):
        a, b = self.agent(), self.agent()
        self.bash(a, "echo a >> b.txt")
        self.bash(b, "echo b > c.txt")
        sa = next(m for m in a.middleware if isinstance(m, u.EditUndo)).shadow
        sb = next(m for m in b.middleware if isinstance(m, u.EditUndo)).shadow
        self.assertNotEqual(sa.index, sb.index)
        _, out, err = self.call(b, "undo_edit")
        self.assertFalse(err, out)
        self.assertFalse((self.ws / "c.txt").exists())
        self.assertIn("a", (self.ws / "b.txt").read_text())


if __name__ == "__main__":
    unittest.main()
