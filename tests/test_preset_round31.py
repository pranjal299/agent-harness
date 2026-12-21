"""Lead round 31: the preset trims small early results out of a clear batch (context.clear_trim_head)."""
import unittest

from harness.config import HarnessConfig, recommended
from harness.context.flags import param


class PresetRound31(unittest.TestCase):
    def test_on_in_recommended_off_by_default(self):
        self.assertTrue(param(recommended(), "clear_trim_head"))
        self.assertFalse(param(HarnessConfig.full(), "clear_trim_head"))
        self.assertTrue(recommended().on("cost_aware_clearing"))  # the setting only acts under this flag


if __name__ == "__main__":
    unittest.main()
