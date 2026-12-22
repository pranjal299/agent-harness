"""Each compaction counts the paths read or written before it that are still named after it; context.ledger_writes
carries the written paths in the rebuilt first message (context-round54.md)."""
from __future__ import annotations

import dataclasses
import unittest

from harness import context
from harness.agent import Agent, SimClock
from harness.models.scripted import ScriptedModel, call
from tests.test_context_flags import _cfg, _workspace


def _agent(**extra):
    cfg = _cfg().with_("compaction_read_ledger")
    cfg = dataclasses.replace(cfg, compaction_keep_last=1, extra={**cfg.extra, **extra})
    script = [call("read_file", path="f0.txt"), call("write_file", path="out/a.txt", content="x"),
              call("write_file", path="out/b.txt", content="y"), call("read_file", path="f1.txt"),
              call("finish", summary="done")]
    a = Agent(ScriptedModel(script, compact_text="SUMMARY"), _workspace(n_files=2), cfg, clock=SimClock())
    a.run("Do it.")
    return a


class CompactionPathsTest(unittest.TestCase):
    def test_counts_paths_and_written_ones_lost_by_default(self):
        a = _agent()
        context.compact(a)
        self.assertEqual(a.stats["compaction_paths_read"], 2)
        self.assertEqual(a.stats["compaction_paths_read_kept"], 2)  # read ledger
        self.assertEqual(a.stats["compaction_paths_written"], 2)
        self.assertLess(a.stats["compaction_paths_written_kept"], 2)

    def test_ledger_writes_keeps_them_across_compactions(self):
        a = _agent(**{"context.ledger_writes": True})
        context.compact(a)
        self.assertEqual(a.stats["compaction_paths_written_kept"], 2)
        self.assertIn("Files you wrote or edited this session", a.messages[0].content)
        context.compact(a)  # carried in the first message's meta
        self.assertIn("out/a.txt", a.messages[0].content)
        self.assertEqual(a.messages[0].meta["written_files"], ["out/a.txt", "out/b.txt"])


if __name__ == "__main__":
    unittest.main()
