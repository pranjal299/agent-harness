"""Efficiency regression check for the tool-layer families (see harness/tools/bench/efficiency.py)."""
from __future__ import annotations

import json
import unittest

from harness.config import HarnessConfig
from harness.tools.bench import efficiency as E


class ToolsEfficiencyTests(unittest.TestCase):
    def test_full_config_within_baseline(self):
        problems = E.compare(json.loads(E.BASELINE.read_text()), E.measure())
        self.assertEqual(problems, [], "Tool families got more expensive or less successful. If intended, "
                                       "run: python -m harness.tools.bench.efficiency --update")

    def test_check_catches_a_costlier_config(self):
        base = json.loads(E.BASELINE.read_text())
        worse = E.measure(HarnessConfig.full().without("result_shaping"), families=("tools_long_output",))
        problems = E.compare({k: v for k, v in base.items() if k.startswith("tools_long_output")}, worse)
        self.assertTrue(any("cost" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()
