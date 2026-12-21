"""cost_aware_clearing: clear only when the freed tokens, re-read over the horizon, outweigh rewriting the
cached history after the first cleared result."""
from __future__ import annotations

import dataclasses
import unittest

from harness.config import HarnessConfig, recommended
from harness.context.manager import READ_PRICE, WRITE_PRICE, _worth_it
from harness.types import Message


class _Agent:
    def __init__(self, cfg, msgs):
        self.config, self.messages, self.stats, self.step = cfg, msgs, {}, 0


def _cfg(**extra):
    cfg = HarnessConfig.full(context_window=200_000).with_("cost_aware_clearing")
    return dataclasses.replace(cfg, extra={**cfg.extra, **extra})


def _msgs(freed_words: int, suffix_words: int):
    old = Message("tool", "word " * freed_words, name="read_file")
    later = [Message("assistant", "step " * suffix_words)]
    return [Message("user", "task")] + [old] + later, [old]


class CostAwareClearingTest(unittest.TestCase):
    def test_large_result_small_history_after_it_is_cleared(self):
        msgs, todo = _msgs(4_000, 200)
        self.assertTrue(_worth_it(_Agent(_cfg(), msgs), todo))

    def test_small_result_long_history_after_it_is_kept(self):
        msgs, todo = _msgs(200, 20_000)
        a = _Agent(_cfg(), msgs)
        self.assertFalse(_worth_it(a, todo))
        self.assertEqual(a.stats["clears_skipped"], 1)

    def test_horizon_scales_the_threshold(self):
        msgs, todo = _msgs(1_000, 4_000)  # pays only if turns x 0.1 x freed > 1.15 x suffix: turns > ~46
        self.assertFalse(_worth_it(_Agent(_cfg(**{"context.clear_horizon": 25}), msgs), todo))
        self.assertTrue(_worth_it(_Agent(_cfg(**{"context.clear_horizon": 60}), msgs), todo))
        self.assertAlmostEqual(WRITE_PRICE - READ_PRICE, 1.15)

    def test_pressure_clears_anyway(self):
        msgs, todo = _msgs(200, 20_000)
        cfg = dataclasses.replace(_cfg(), context_window=30_000)  # over half the window is in use
        self.assertTrue(_worth_it(_Agent(cfg, msgs), todo))

    def test_evictions_can_be_left_ungated(self):
        msgs, todo = _msgs(200, 20_000)
        a = _Agent(_cfg(**{"context.cost_gate_evictions": False}), msgs)
        self.assertTrue(_worth_it(a, todo, eviction=True))
        self.assertFalse(_worth_it(a, todo))

    def test_off_by_default(self):
        self.assertFalse(HarnessConfig.full().on("cost_aware_clearing"))
        self.assertTrue(recommended().on("cost_aware_clearing"))  # on in the preset since lead round 19
        msgs, todo = _msgs(200, 20_000)
        self.assertTrue(_worth_it(_Agent(HarnessConfig.full(), msgs), todo))


if __name__ == "__main__":
    unittest.main()
