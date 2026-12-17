import unittest

from harness.cache import CacheSimulator, ThinkingBinding
from harness.types import Message, ModelRequest


def _req(msgs, system="S", purpose="act"):
    return ModelRequest(system=system, messages=[Message(*m) for m in msgs], tools=[], purpose=purpose)


U, A1, T1, A2, T2 = ("user", "task"), ("assistant", "a1"), ("user", "r1"), ("assistant", "a2"), ("user", "r2")


class ThinkingBindingTest(unittest.TestCase):
    def test_append_only_keeps_every_block(self):
        t = ThinkingBinding()
        for msgs in ([U], [U, A1, T1], [U, A1, T1, A2, T2]):
            t.observe(_req(msgs))
        self.assertEqual(t.stats(), {"thinking_turns": 2, "thinking_invalidated": 0, "thinking_edit_requests": 0,
                                     "thinking_recent_slots": 3, "thinking_recent_kept": 3})

    def test_editing_an_old_result_invalidates_later_turns_once(self):
        t = ThinkingBinding()
        t.observe(_req([U]))
        t.observe(_req([U, A1, T1]))
        t.observe(_req([U, A1, ("user", "[cleared]"), A2, T2]))  # A2 came from the unedited request
        self.assertEqual((t.turns, t.invalidated, t.edit_requests), (2, 1, 1))
        t.observe(_req([U, A1, ("user", "[cleared]"), A2, T2, ("assistant", "a3"), ("user", "r3")]))
        self.assertEqual((t.turns, t.invalidated), (3, 1))  # a3 is bound to the edited prefix: valid

    def test_edit_before_first_turn_and_system_rebuild(self):
        t = ThinkingBinding()
        t.observe(_req([U]))
        t.observe(_req([U, A1, T1]))
        t.observe(_req([U, A1, T1, A2, T2], system="S2"))
        self.assertEqual((t.turns, t.invalidated), (2, 2))

    def test_removed_turns_are_not_counted(self):
        t = ThinkingBinding()
        t.observe(_req([U]))
        t.observe(_req([U, A1, T1]))
        t.observe(_req([U, A1, T1, A2, T2]))
        t.observe(_req([("user", "summary")]))  # simple compaction: nothing replayed
        self.assertEqual(t.invalidated, 0)

    def test_keep_tail_compaction_counts_the_tail(self):
        t = ThinkingBinding()
        t.observe(_req([U]))
        t.observe(_req([U, A1, T1]))
        t.observe(_req([U, A1, T1, A2, T2]))
        t.observe(_req([("user", "summary"), A2, T2]))
        self.assertEqual(t.invalidated, 1)

    def test_only_main_loop_requests_and_survives_cache_reset(self):
        c = CacheSimulator()
        c.account(_req([U]))
        c.account(_req([U, A1, T1]))
        c.account(_req([("user", "whole history")], system="C", purpose="compact"))
        c.reset()
        c.account(_req([("user", "summary"), A1, T1]))
        self.assertEqual(c.thinking.invalidated, 1)


if __name__ == "__main__":
    unittest.main()
