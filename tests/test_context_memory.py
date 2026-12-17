import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness.agent import Agent, SimClock
from harness.config import HarnessConfig
from harness.context.memory import MEMORY_FOLDER, MemoryStore
from harness.models.scripted import ScriptedModel
from harness.tools.base import ToolError


class MemoryStoreTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.st = MemoryStore(self.root, max_file_chars=200, max_files=2)

    def test_create_view_replace_delete(self):
        self.st.create("/memories/release.md", "How to release\n- run x\n")
        self.assertIn("release.md: How to release", self.st.index())
        self.assertEqual(self.st.view("release.md"), "How to release\n- run x\n")
        self.st.str_replace("release.md", "run x", "run y")
        self.assertIn("run y", self.st.view("release.md"))
        self.st.delete("release.md")
        self.assertEqual(self.st.files(), [])

    def test_paths_stay_inside_the_folder(self):
        for bad in ("../escape.md", "/memories/../../etc/passwd", "a/../../b"):
            with self.assertRaises(ToolError):
                self.st.create(bad, "x")
        with self.assertRaises(ToolError):
            self.st.delete("")

    def test_caps(self):
        with self.assertRaises(ToolError):
            self.st.create("big.md", "x" * 500)
        self.st.create("a.md", "a")
        self.st.create("b.md", "b")
        with self.assertRaises(ToolError):
            self.st.create("c.md", "c")
        self.st.create("a.md", "a2")  # overwriting an existing file is fine when full

    def test_str_replace_needs_one_match(self):
        self.st.create("a.md", "x x")
        with self.assertRaises(ToolError):
            self.st.str_replace("a.md", "x", "y")


class MemoryFolderMiddlewareTest(unittest.TestCase):
    def _agent(self, mem: Path, **extra):
        cfg = HarnessConfig.full().with_(MEMORY_FOLDER)
        cfg = replace(cfg, extra={**cfg.extra, "context.memory_dir": str(mem), **extra}, max_steps=3,
                      env_bootstrap=False, checkpointing=False)
        ws = Path(tempfile.mkdtemp())
        return Agent(ScriptedModel([]), ws, cfg, clock=SimClock())

    def test_off_by_default(self):
        self.assertFalse(HarnessConfig.full().on(MEMORY_FOLDER))

    def test_index_in_system_prompt_frozen_for_session(self):
        mem = Path(tempfile.mkdtemp())
        (mem / "release.md").write_text("How to cut a release\n- run tools/release.py\n")
        a = self._agent(mem)
        a.messages = []
        for m in a.middleware:
            m.on_start(a)
        sys1 = a._build_request().system
        self.assertIn("release.md: How to cut a release", sys1)
        self.assertIn('<untrusted-data source="memory-index">', sys1)
        a.registry.get("memory_create").fn(a.ctx, {"path": "new.md", "text": "New lesson"})
        for m in a.middleware:
            m.on_start(a)  # a resume calls on_start again: no second copy
        self.assertEqual(a._build_request().system, sys1)
        self.assertTrue((mem / "new.md").exists())
        self.assertEqual(a.stats["memory_writes"], 1)

    def test_noindex_variant_asks_to_list(self):
        mem = Path(tempfile.mkdtemp())
        (mem / "release.md").write_text("How to cut a release\n")
        a = self._agent(mem, **{"context.memory_index": False})
        for m in a.middleware:
            m.on_start(a)
        s = a._build_request().system
        self.assertNotIn("release.md", s)
        self.assertIn("memory_view (path '')", s)


class OrgReleaseSeriesTest(unittest.TestCase):
    def test_memory_shortens_later_sessions(self):
        from evals.runner import run_episode
        from evals.tasks.orgrelease import OrgReleaseTask

        mem = tempfile.mkdtemp()
        on = HarnessConfig.full().with_(MEMORY_FOLDER)
        on = replace(on, extra={**on.extra, "context.memory_dir": mem})
        off = HarnessConfig.full()
        s1 = run_episode(OrgReleaseTask.for_session(1), 3, on, "strong")
        s2_on = run_episode(OrgReleaseTask.for_session(2), 3, on, "strong")
        s2_off = run_episode(OrgReleaseTask.for_session(2), 3, off, "strong")
        self.assertTrue(s1["success"] and s2_on["success"] and s2_off["success"])
        self.assertTrue((Path(mem) / "release.md").exists())
        self.assertLess(s2_on["steps"], s2_off["steps"])
        s4 = run_episode(OrgReleaseTask.for_session(4), 3, on, "strong")  # channel changed: stale memory
        self.assertTrue(s4["success"])
        self.assertIn(OrgReleaseTask.for_session(4)(3).new_channel, (Path(mem) / "release.md").read_text())


if __name__ == "__main__":
    unittest.main()
