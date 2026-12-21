"""Lead round 33: a session saved by an older release must resume under this one (Caltech, arXiv 2612.25364:
test a harness update on checkpoints written by the old version). tests/fixtures/checkpoints/<commit>/ holds a
checkpoint written mid-run by main at that commit (Dec 17 first core, round 14, round 26), with the workspace
files as they stood; make_checkpoint.py made them. The resumed run must keep the whole earlier history, give
every earlier call its result, carry on from the saved step, and finish."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent
from harness.agent import SimClock
from harness.config import HarnessConfig
from harness.models.scripted import ScriptedModel, call
from tests.test_core_round27 import paired

FIX = Path(__file__).parent / "fixtures" / "checkpoints"
VERSIONS = ("6989303", "6e7c842", "2edf13a")


class Spy(ScriptedModel):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.seen = []

    def complete(self, req):
        if req.purpose == "act":
            self.seen.append(req)
        return super().complete(req)


def restore(version: str) -> Path:
    ws = Path(tempfile.mkdtemp(prefix="hx_old_"))
    src = FIX / version
    for f in ("notes.txt", "out.txt"):
        shutil.copy(src / f, ws / f)
    (ws / ".harness").mkdir()
    shutil.copy(src / "checkpoint.json", ws / ".harness" / "checkpoint.json")
    return ws


class OldCheckpoints(unittest.TestCase):
    def _resume(self, version, cfg=None):
        ws = restore(version)
        model = Spy([[call("bash", command="cat out.txt notes.txt")], "done"])
        a = Agent(model, ws, cfg or HarnessConfig.full(), clock=SimClock())
        res = a.run("Uppercase the first line of notes.txt into out.txt, then append gamma to notes.txt.", resume=True)
        return ws, a, model, res

    def test_each_old_version_resumes_and_finishes(self):
        for v in VERSIONS:
            with self.subTest(version=v):
                saved = json.loads((FIX / v / "checkpoint.json").read_text())
                ws, a, model, res = self._resume(v)
                self.assertIsNone(res.error)
                self.assertTrue(res.finished)
                self.assertTrue(paired(res.messages))
                first = model.seen[0].messages
                text = "\n".join(m.text() for m in first)
                for m in saved["messages"]:
                    if m["role"] == "tool":
                        self.assertIn(m["content"].strip().splitlines()[0][:40], text)
                self.assertGreater(res.steps, saved["step"])  # carried on from the saved step
                self.assertEqual((ws / "out.txt").read_text(), "ALPHA\n")
                self.assertIn("gamma", (ws / "notes.txt").read_text())

    def test_reads_survive_a_moved_workspace(self):
        # The fixtures were written under /tmp/ck_*; restored elsewhere, the earlier reads still count, so an
        # edit of a file the old session wrote is accepted, and a file changed since is refused as stale.
        for v in VERSIONS:
            with self.subTest(version=v):
                ws = restore(v)
                (ws / "notes.txt").write_text("changed since\n")
                model = Spy([[call("edit_file", path="out.txt", old_string="ALPHA", new_string="ALPHA!")],
                             [call("edit_file", path="notes.txt", old_string="changed", new_string="x")], "done"])
                a = Agent(model, ws, HarnessConfig.full(), clock=SimClock())
                a.run("t", resume=True)
                self.assertEqual((ws / "out.txt").read_text(), "ALPHA!\n")
                self.assertEqual((ws / "notes.txt").read_text(), "changed since\n")
                last = [m.content for m in a.messages if m.role == "tool"][-1]
                self.assertIn("changed", last.lower())

    def test_new_checkpoints_carry_the_root_and_move_cleanly(self):
        from harness.agent import rebase_reads
        reads = {"/old/ws/a/b.py": "h1", "/old/ws/c.txt": "h2", "/elsewhere/x.txt": "h3"}
        out = rebase_reads(reads, "/old/ws", Path("/new/place"))
        self.assertEqual(out["/new/place/a/b.py"], "h1")
        self.assertEqual(out["/new/place/c.txt"], "h2")
        self.assertEqual(out["/elsewhere/x.txt"], "h3")  # outside the old root: left as it was

    def test_recommended_preset_resumes_them_too(self):
        from harness.config import recommended
        for v in VERSIONS:
            with self.subTest(version=v):
                ws, a, model, res = self._resume(v, recommended())
                self.assertIsNone(res.error)
                self.assertTrue(res.finished)
                self.assertTrue(paired(res.messages))


if __name__ == "__main__":
    unittest.main()
