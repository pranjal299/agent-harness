"""atomic_writes (tools round 103): file tools never leave a cut-off file."""
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import fs, sandbox
from harness.tools.bench import atomic_writes as bench
from harness.types import ToolCall


class AtomicTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def _agent(self, cfg=None):
        return Agent(ScriptedModel([]), self.ws, cfg or HarnessConfig.full())

    def test_failed_write_leaves_old_file(self):
        (self.ws / "a.txt").write_text("old\n")
        a = self._agent()
        a._execute_call(ToolCall("r", "read_file", {"path": "a.txt"}))
        real = os.fdopen

        def broken(fd, *args, **kw):
            f = real(fd, *args, **kw)
            orig = f.write

            def w(text):
                orig(text[:2])
                raise OSError(28, "No space left on device")
            f.write = w
            return f
        with mock.patch("os.fdopen", broken):
            out = str(a._execute_call(ToolCall("w", "write_file", {"path": "a.txt", "content": "new content\n"}))[1])
        self.assertIn("Edit NOT applied", out)
        self.assertEqual((self.ws / "a.txt").read_text(), "old\n")
        self.assertEqual([f for f in os.listdir(self.ws) if f.endswith(".harness-tmp")], [])

    def test_old_temp_files_cleared(self):
        (self.ws / "a.txt").write_text("old\n")
        t = self.ws / ".a.txt.x1.harness-tmp"
        t.write_text("partial")
        past = time.time() - 120
        os.utime(t, (past, past))
        a = self._agent()
        a._execute_call(ToolCall("r", "read_file", {"path": "a.txt"}))
        a._execute_call(ToolCall("w", "write_file", {"path": "a.txt", "content": "new\n"}))
        self.assertFalse(t.exists())

    def test_side_effects(self):
        r = bench.side_effects("on")
        self.assertTrue(r["mode_kept"] and r["hard_link_shared"] and r["symlink_kept"])
        self.assertEqual(r["temp_files_left"], 0)
        self.assertEqual(r["new_file_mode"], bench.side_effects("off")["new_file_mode"])

    @unittest.skipUnless(sandbox.available(), "needs user namespaces for the small tmpfs")
    def test_full_disk(self):
        self.assertFalse(bench.full_disk("off")["intact"])
        self.assertTrue(bench.full_disk("on")["intact"])


if __name__ == "__main__":
    unittest.main()
