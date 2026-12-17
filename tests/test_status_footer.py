"""status_footer: the line is added, and it never edits a request that was already sent (append-only)."""
from __future__ import annotations

import unittest
from unittest import mock

from harness import cache as cachemod
from evals.runner import run_episode
from evals.suite import FAMILIES, config_by_name

FROZEN = "recommended|-episode_eviction|-clear_old_tool_results"


def _run(name: str, family: str = "longread", seed: int = 0):
    made = []
    init = cachemod.CacheSimulator.__init__

    def tracking(self):
        init(self)
        made.append(self)

    with mock.patch.object(cachemod.CacheSimulator, "__init__", tracking):
        r = run_episode(FAMILIES[family], seed, config_by_name(name), "mid")
    edits = sum(c.thinking.stats()["thinking_edit_requests"] for c in made)
    return r, edits


class StatusFooterTest(unittest.TestCase):
    def test_footer_is_added_each_turn(self):
        r, _ = _run("recommended|+status_footer")
        self.assertGreater(r["stats"].get("footers", 0), 0)

    def test_footer_adds_no_history_edits(self):
        _, base = _run(FROZEN)
        _, with_footer = _run(FROZEN + "|+status_footer")
        self.assertEqual(base, 0)
        self.assertEqual(with_footer, 0)

    def test_off_in_recommended(self):
        self.assertFalse(config_by_name("recommended").on("status_footer"))


if __name__ == "__main__":
    unittest.main()
