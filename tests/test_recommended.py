import unittest

from harness.config import HarnessConfig, all_flags, recommended
from harness.recommended import RECOMMENDED_OFF, RECOMMENDED_ON


def shipped_flags() -> list[str]:
    # Other tests register throwaway flags (named test_*) in the same process.
    return [f for f in all_flags() if not f.startswith("test_")]


class RecommendedPresetTest(unittest.TestCase):
    def test_every_flag_off_in_full_is_listed_as_off(self):
        # A default-off flag that is not in RECOMMENDED_OFF would silently stay off in the
        # recommended preset and be skipped by leave-one-out (context-round12.md).
        full = HarnessConfig.full()
        listed = set(RECOMMENDED_OFF) | set(RECOMMENDED_ON)
        silently_off = [f for f in shipped_flags() if not full.on(f) and f not in listed]
        self.assertEqual(silently_off, [])

    def test_recommended_is_exactly_all_flags_minus_the_off_list(self):
        on = [f for f in recommended().enabled() if not f.startswith("test_")]
        self.assertEqual(sorted(on), sorted(set(shipped_flags()) - set(RECOMMENDED_OFF)))

    def test_lists_name_real_flags_and_do_not_overlap(self):
        self.assertEqual([f for f in RECOMMENDED_OFF + RECOMMENDED_ON if f not in all_flags()], [])
        self.assertEqual(set(RECOMMENDED_OFF) & set(RECOMMENDED_ON), set())


if __name__ == "__main__":
    unittest.main()
