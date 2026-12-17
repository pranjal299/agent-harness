"""Parameterised config names for evals (live-runs-queue.md prerequisite 3) and the context task families."""
import unittest

from evals.suite import FAMILIES, config_by_name
from harness.config import HarnessConfig


class ConfigNameModifiersTest(unittest.TestCase):
    def test_plain_names_unchanged(self):
        self.assertEqual(config_by_name("full"), HarnessConfig.full())
        self.assertEqual(config_by_name("-compaction"), HarnessConfig.full().without("compaction"))

    def test_modifiers(self):
        c = config_by_name("full|+episode_eviction|context.evict_requires_use=false|clear_trigger_tokens=50000")
        self.assertTrue(c.on("episode_eviction"))
        self.assertIs(c.extra["context.evict_requires_use"], False)
        self.assertEqual(c.clear_trigger_tokens, 50_000)
        self.assertFalse(config_by_name("full|-compaction").on("compaction"))

    def test_bad_modifier_is_an_error(self):
        with self.assertRaises(KeyError):
            config_by_name("full|no_such_field=1")
        with self.assertRaises(KeyError):
            config_by_name("full|junk")

    def test_context_families_registered(self):
        self.assertIn("benchreport", FAMILIES)
        self.assertIn("benchreport_bp", FAMILIES)


if __name__ == "__main__":
    unittest.main()
