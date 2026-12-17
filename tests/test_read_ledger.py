"""compaction_read_ledger: after compaction, every file read this session is listed, across compactions."""
from __future__ import annotations

import dataclasses
import unittest

from harness.agent import Agent, SimClock
from harness.models.scripted import ScriptedModel
from tests.test_context_flags import _cfg, _reads, _workspace

LEDGER = "Files already read this session"


def _run(cfg, n=14):
    model = ScriptedModel(_reads(n), compact_text="SUMMARY")
    a = Agent(model, _workspace(n_files=n), cfg, clock=SimClock())
    res = a.run("read all")
    firsts = [r.messages[0].content for r in model.requests if r.purpose == "act" and r.messages]
    return res, a, firsts


class ReadLedgerTest(unittest.TestCase):
    def setUp(self):
        self.base = _cfg(context_window=12_000).without("clear_old_tool_results")

    def test_lists_all_reads_across_compactions(self):
        res, a, firsts = _run(self.base.with_("compaction_read_ledger"))
        self.assertGreaterEqual(res.stats["compactions"], 2)
        last = [f for f in firsts if LEDGER in f][-1]
        line = [ln for ln in last.splitlines() if ln.startswith(LEDGER)][0]
        listed = line.split("): ", 1)[1].split(", ")
        self.assertIn("f0.txt", listed)  # read before the first compaction, still listed after the second
        self.assertEqual(listed, sorted(set(listed), key=listed.index))  # no duplicates, oldest first
        self.assertNotIn("Recently read files", last)
        self.assertEqual(a.messages[0].meta["read_files"][0], "f0.txt")

    def test_off_keeps_the_recent_five(self):
        res, a, firsts = _run(self.base)
        self.assertGreaterEqual(res.stats["compactions"], 1)
        after = [f for f in firsts if "Earlier context was compacted" in f]
        self.assertTrue(after)
        self.assertNotIn(LEDGER, after[-1])
        self.assertIn("Recently read files", after[-1])

    def test_cap_keeps_the_newest(self):
        cfg = self.base.with_("compaction_read_ledger")
        cfg = dataclasses.replace(cfg, extra={**cfg.extra, "context.read_ledger_max": 3})
        _, a, _ = _run(cfg)
        self.assertLessEqual(len(a.messages[0].meta["read_files"]), 3)
        self.assertNotIn("f0.txt", a.messages[0].meta["read_files"])

    def test_off_by_default(self):
        from harness.config import HarnessConfig
        from harness.config import recommended
        self.assertFalse(HarnessConfig.full().on("compaction_read_ledger"))
        self.assertTrue(recommended().on("compaction_read_ledger"))  # lead round 10


if __name__ == "__main__":
    unittest.main()
