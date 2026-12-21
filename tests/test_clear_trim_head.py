"""context.clear_trim_head (cost_aware_clearing): a clear re-writes everything after its first cleared result, so
a small early result is left out of the batch when clearing it costs more than it frees (context-round44.md)."""
from __future__ import annotations

import dataclasses
import unittest

from harness.config import HarnessConfig
from harness.context.manager import _trim_head
from harness.types import Message


class _Agent:
    def __init__(self, cfg, msgs):
        self.config, self.messages, self.stats, self.step = cfg, msgs, {}, 0


def _cfg(window=200_000, **extra):
    cfg = HarnessConfig.full(context_window=window).with_("cost_aware_clearing")
    return dataclasses.replace(cfg, extra={**cfg.extra, "context.clear_trim_head": True, **extra})


def _layout():
    todo_old = Message("tool", "item " * 150, name="todo_write")
    gap = Message("assistant", "step " * 6_000)
    big = Message("tool", "word " * 8_000, name="read_file")
    tail = Message("assistant", "step " * 500)
    return [Message("user", "task"), todo_old, gap, big, tail], [todo_old, big]


class ClearTrimHeadTest(unittest.TestCase):
    def test_small_early_result_is_left_out(self):
        msgs, todo = _layout()
        a = _Agent(_cfg(), msgs)
        self.assertEqual(_trim_head(a, todo), [todo[1]])
        self.assertEqual(a.stats["clear_head_trimmed"], 1)

    def test_off_by_default(self):
        msgs, todo = _layout()
        cfg = dataclasses.replace(_cfg(), extra={})
        self.assertEqual(_trim_head(_Agent(cfg, msgs), todo), todo)

    def test_needs_cost_aware_clearing(self):
        msgs, todo = _layout()
        cfg = _cfg().without("cost_aware_clearing")
        self.assertEqual(_trim_head(_Agent(cfg, msgs), todo), todo)

    def test_window_pressure_keeps_whole_batch(self):
        msgs, todo = _layout()
        self.assertEqual(_trim_head(_Agent(_cfg(window=20_000), msgs), todo), todo)

    def test_early_result_that_pays_is_kept(self):
        early = Message("tool", "word " * 8_000, name="read_file")
        late = Message("tool", "word " * 200, name="list_dir")
        msgs = [Message("user", "task"), early, Message("assistant", "x " * 100), late, Message("assistant", "y")]
        self.assertEqual(_trim_head(_Agent(_cfg(), msgs), [early, late]), [early, late])


if __name__ == "__main__":
    unittest.main()
