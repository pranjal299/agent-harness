"""Lead round 31: the preset trims small early results out of a clear batch (context.clear_trim_head)."""
import unittest

from harness.config import HarnessConfig, recommended
from harness.context.flags import param


class PresetRound31(unittest.TestCase):
    def test_on_in_recommended_off_by_default(self):
        self.assertTrue(param(recommended(), "clear_trim_head"))
        self.assertFalse(param(HarnessConfig.full(), "clear_trim_head"))
        self.assertTrue(recommended().on("cost_aware_clearing"))  # the setting only acts under this flag

    def test_loaded_skills_are_never_cleared_in_recommended(self):  # lead round 34
        self.assertEqual(param(recommended(), "clear_skip_tools"), "load_skill")
        self.assertEqual(param(HarnessConfig.full(), "clear_skip_tools"), "")

    def test_reused_results_are_kept_in_recommended(self):  # lead round 35
        self.assertIs(param(recommended(), "evict_keep_reused"), True)
        self.assertIs(param(HarnessConfig.full(), "evict_keep_reused"), False)

    def test_preset_keeps_twenty_recent_results(self):  # lead round 36
        self.assertEqual(recommended().clear_keep_last, 20)
        self.assertEqual(HarnessConfig.full().clear_keep_last, 4)
        self.assertNotIn("clear_keep_last", recommended().extra)


if __name__ == "__main__":
    unittest.main()
