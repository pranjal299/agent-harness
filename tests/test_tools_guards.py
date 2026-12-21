"""guards_fail_closed (tools round 105): approvers need a clear yes; guard faults refuse the call."""
import unittest

from harness import HarnessConfig
from harness.tools import guards
from harness.tools.base import ToolError
from harness.tools.bench import guard_faults as bench


class _A:
    def __init__(self, cfg):
        self.config, self.stats = cfg, {}


class GuardsTest(unittest.TestCase):
    def test_approved(self):
        on, off = HarnessConfig.full(), HarnessConfig.full().without("guards_fail_closed")
        for ans in (True, "yes", "Allow", " approved "):
            self.assertTrue(guards.approved(on, ans), ans)
        for ans in ("no", "false", "0", {"decision": "deny"}, 1, None, False, "blocked: x"):
            self.assertFalse(guards.approved(on, ans), ans)
        self.assertTrue(guards.approved(off, "no"))  # the old bool() reading

    def test_run_check(self):
        a = _A(HarnessConfig.full())

        def boom():
            raise RuntimeError("bug")
        with self.assertRaises(ToolError) as cm:
            guards.run_check(a, "test guard", "t", boom)
        self.assertIn("test guard check failed", cm.exception.message)
        self.assertEqual(a.stats["guard_failures"], 1)

        def refuse():
            raise ToolError("no")
        with self.assertRaises(ToolError) as cm:
            guards.run_check(a, "g", "t", refuse)
        self.assertEqual(cm.exception.message, "no")
        self.assertEqual(guards.run_check(a, "g", "t", lambda: 5), 5)
        off = _A(HarnessConfig.full().without("guards_fail_closed"))
        with self.assertRaises(RuntimeError):
            guards.run_check(off, "g", "t", boom)

    def test_bench(self):
        r = bench.run()
        self.assertTrue(all(v == "refused" for v in r["on"]["faults"].values()))
        self.assertTrue(all(v == "ran" for v in r["on"]["benign"].values()))
        self.assertGreaterEqual(sum(v == "ran" for v in r["off"]["faults"].values()), 6)


if __name__ == "__main__":
    unittest.main()
