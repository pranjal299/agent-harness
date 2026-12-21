"""Lead round 22: files the harness owns survive a crash in the middle of a write (PromptCrash, arXiv
2612.18011). A crash leaves the old file or the new one, never an empty or half-written one, and a run
resumes from an unreadable checkpoint instead of failing."""
from __future__ import annotations

import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import Agent, atomic
from harness.agent import SimClock
from harness.config import HarnessConfig
from harness.context.memory import MemoryStore
from harness.models.scripted import ScriptedModel, call
from harness.types import ModelResponse
from tests.test_harness import ws


class SimulatedCrash(Exception):  # the name Agent.run lets through
    pass


def _crash(*a, **k):
    raise SimulatedCrash()


def _leftovers(d: Path) -> list[str]:
    return [p.name for p in d.rglob("*") if atomic.is_temp(p)]


class WriteText(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="hx_atomic_"))

    def test_replaces_and_leaves_nothing_behind(self):
        p = self.d / "a.json"
        atomic.write_text(p, "old")
        atomic.write_text(p, "new")
        self.assertEqual(p.read_text(), "new")
        self.assertEqual(_leftovers(self.d), [])

    def test_crash_before_rename_keeps_old_file(self):
        p = self.d / "a.json"
        p.write_text('{"step": 3}')
        with mock.patch.object(atomic.os, "replace", _crash):
            with self.assertRaises(SimulatedCrash):
                atomic.write_text(p, '{"step": 4, "long": "' + "x" * 10000 + '"}')
        self.assertEqual(json.loads(p.read_text()), {"step": 3})
        self.assertEqual(_leftovers(self.d), [])

    def test_crash_mid_data_keeps_old_file(self):
        p = self.d / "a.txt"
        p.write_text("whole\n")
        with mock.patch.object(atomic.os, "fsync", _crash):
            with self.assertRaises(SimulatedCrash):
                atomic.write_text(p, "half")
        self.assertEqual(p.read_text(), "whole\n")

    def test_in_place_write_would_have_lost_the_file(self):
        # the failure mode being fixed: a plain open('w') truncates before the data lands
        p = self.d / "a.txt"
        p.write_text("whole\n")
        try:
            with open(p, "w") as f:
                raise SimulatedCrash()
        except SimulatedCrash:
            pass
        self.assertEqual(p.read_text(), "")

    def test_keeps_mode_symlink_and_hard_link(self):
        p = self.d / "run.sh"
        p.write_text("echo 1\n")
        os.chmod(p, 0o750)
        atomic.write_text(p, "echo 2\n")
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o750)
        link = self.d / "link.sh"
        link.symlink_to(p)
        atomic.write_text(link, "echo 3\n")
        self.assertTrue(link.is_symlink())
        self.assertEqual(p.read_text(), "echo 3\n")
        hard = self.d / "hard.sh"
        os.link(p, hard)
        atomic.write_text(p, "echo 4\n")
        self.assertEqual(hard.read_text(), "echo 4\n")

    def test_new_file_gets_usual_mode(self):
        p = self.d / "new.txt"
        atomic.write_text(p, "x")
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o666 & ~atomic._UMASK)

    def test_memory_listing_skips_leftovers(self):
        mem = MemoryStore(self.d)
        mem.create("notes.md", "a fact")
        (self.d / (".notes.md.abc" + atomic.TMP_SUFFIX)).write_text("half")
        self.assertEqual(mem.files(), ["notes.md"])


def script():
    return [ModelResponse("", [call("bash", command=f"echo step{i}")]) for i in range(4)] + ["all done"]


class Checkpoints(unittest.TestCase):
    def _cfg(self):
        return HarnessConfig.full()

    def test_crash_while_saving_checkpoint_resumes(self):
        w = ws({})
        model = ScriptedModel(script())
        real, n = atomic.write_text, {"k": 0}

        def flaky(path, text, *a, **k):
            if Path(path).name == "checkpoint.json":
                n["k"] += 1
                if n["k"] == 3:
                    raise SimulatedCrash()
            return real(path, text, *a, **k)

        with mock.patch.object(atomic, "write_text", flaky):
            with self.assertRaises(SimulatedCrash):
                Agent(model, w, self._cfg(), clock=SimClock()).run("t", resume=True)
        res = Agent(model, w, self._cfg(), clock=SimClock()).run("t", resume=True)
        self.assertTrue(res.finished)
        self.assertEqual(res.stats.get("checkpoint_unreadable", 0), 0)
        calls = [t.args.get("command") for m in res.messages for t in m.tool_calls]
        self.assertEqual(len(calls), len(set(calls)))

    def _crash_after(self, w, at):
        class Crashing:
            def __init__(self, inner):
                self.inner, self.name, self.n = inner, "crashing", 0

            def complete(self, req):
                if req.purpose == "act":
                    self.n += 1
                    if self.n == at:
                        raise SimulatedCrash()
                return self.inner.complete(req)
        model = ScriptedModel(script())
        with self.assertRaises(SimulatedCrash):
            Agent(Crashing(model), w, self._cfg(), clock=SimClock()).run("t", resume=True)
        return model

    def test_truncated_checkpoint_falls_back_to_previous(self):
        w = ws({})
        model = self._crash_after(w, 4)
        agent = Agent(model, w, self._cfg(), clock=SimClock())
        cp = agent.checkpoint_path
        self.assertTrue(cp.with_suffix(".prev.json").exists())
        cp.write_text(cp.read_text()[: len(cp.read_text()) // 2])  # what an in-place write cut off leaves
        res = agent.run("t", resume=True)
        self.assertTrue(res.finished)
        self.assertEqual(res.stats.get("checkpoint_unreadable", 0), 0)
        self.assertEqual(sum(1 for m in res.messages if "Resumed from a checkpoint" in m.content), 1)

    def test_both_copies_unreadable_starts_over(self):
        w = ws({})
        model = self._crash_after(w, 3)
        agent = Agent(model, w, self._cfg(), clock=SimClock())
        cp = agent.checkpoint_path
        cp.write_text("")
        cp.with_suffix(".prev.json").write_text("{")
        res = agent.run("t", resume=True)
        self.assertIsNone(res.error)
        self.assertEqual(res.stats.get("checkpoint_unreadable"), 1)

    def test_only_previous_left_still_resumes(self):
        w = ws({})
        model = self._crash_after(w, 4)
        agent = Agent(model, w, self._cfg(), clock=SimClock())
        agent.checkpoint_path.unlink()  # crash between moving the old copy aside and writing the new one
        res = agent.run("t", resume=True)
        self.assertTrue(res.finished)
        self.assertEqual(sum(1 for m in res.messages if "Resumed from a checkpoint" in m.content), 1)


class StateGuardCoversFallback(unittest.TestCase):
    def test_previous_checkpoint_is_guarded(self):
        from harness.tools import stateguard
        self.assertIn("checkpoint.prev.json", stateguard.FILES)  # a resumed run trusts it as much as the newest


class EditTool(unittest.TestCase):
    def test_crash_during_write_file_keeps_original(self):
        w = ws({"a.py": "x = 1\n"})
        model = ScriptedModel([
            ModelResponse("", [call("read_file", path="a.py")]),
            ModelResponse("", [call("write_file", path="a.py", content="x = 2\n" * 500)]),
            "done",
        ])
        cfg = HarnessConfig.full()
        with mock.patch.object(atomic.os, "replace", _crash):
            with self.assertRaises(SimulatedCrash):
                Agent(model, w, cfg, clock=SimClock()).run("t")
        self.assertEqual((w / "a.py").read_text(), "x = 1\n")
        self.assertEqual(_leftovers(w), [])


if __name__ == "__main__":
    unittest.main()
