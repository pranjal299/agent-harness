"""repo_map: the start map is capped and sent once, live notes point at definitions, nothing is edited."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import cache as cachemod
from harness.context.repomap import Index, static_map
from evals.runner import run_episode
from evals.suite import FAMILIES, config_by_name

FROZEN = "recommended|-episode_eviction|-clear_old_tool_results"


def _run(name: str, family: str = "bugfix", seed: int = 0):
    made = []
    init = cachemod.CacheSimulator.__init__

    def tracking(self):
        init(self)
        made.append(self)

    with mock.patch.object(cachemod.CacheSimulator, "__init__", tracking):
        r = run_episode(FAMILIES[family], seed, config_by_name(name), "mid")
    edits = sum(c.thinking.stats()["thinking_edit_requests"] for c in made)
    return r, edits


class IndexTest(unittest.TestCase):
    def test_static_map_respects_budget_and_follows_edits(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "pkg").mkdir()
            (root / "pkg" / "a.py").write_text("".join(f"def f{i}(x):\n    return x\n\n" for i in range(200)))
            idx = Index(root)
            idx.refresh()
            text = static_map(idx, 300)
            self.assertIn("pkg/a.py:1: def f0(x):", text)
            self.assertIn("more definitions not shown", text)
            self.assertLess(len(text), 2000)
            (root / "pkg" / "a.py").write_text("# moved\n" + (root / "pkg" / "a.py").read_text())
            idx.refresh()
            self.assertEqual(idx.by_name()["f0"], [("pkg/a.py", 2, "def f0(x):")])


class RepoMapRunTest(unittest.TestCase):
    def test_live_notes_save_steps_on_bugfix(self):
        base, _ = _run("recommended|-repo_map")
        live, _ = _run("recommended|context.repo_map_tokens=0")
        self.assertTrue(live["success"])
        self.assertGreater(live["stats"].get("repo_map_notes", 0), 0)
        self.assertLess(live["steps"], base["steps"])

    def test_adds_no_history_edits(self):
        _, base = _run(FROZEN)
        _, with_map = _run(FROZEN + "|+repo_map")
        self.assertEqual(base, 0)
        self.assertEqual(with_map, 0)

    def test_live_map_on_in_recommended(self):
        # The lead turned the live map on in round 6; the start map stays off (repo_map_tokens = 0).
        self.assertTrue(config_by_name("recommended").on("repo_map"))


if __name__ == "__main__":
    unittest.main()
