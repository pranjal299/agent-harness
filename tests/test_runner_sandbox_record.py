"""Lead round 36: every episode record says which sandbox runtime it was made under (ws/tools round 108)."""
import unittest

from evals.runner import run_episode
from evals.suite import FAMILIES, config_by_name


class SandboxRecordTest(unittest.TestCase):
    def test_record_carries_runtime_strings(self):
        r = run_episode(FAMILIES["needle"], 0, config_by_name("recommended"), "strong")
        rt = r["sandbox_runtime"]
        self.assertIsInstance(rt, dict)
        self.assertIn("kernel", rt)
        self.assertTrue(all(isinstance(v, (str, bool, int, type(None))) for v in rt.values()))


if __name__ == "__main__":
    unittest.main()
