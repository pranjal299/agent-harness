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


class ApproverTimeoutTest(unittest.TestCase):
    """Round 109: an approver that does not answer in time is a no; later asks do not pile up threads."""

    def agent(self, limit):
        import tempfile
        from dataclasses import replace as rep
        from harness import Agent, HarnessConfig
        from harness.models.scripted import ScriptedModel
        base = HarnessConfig.full()
        cfg = rep(base, extra={**base.extra, "guards_fail_closed.approver_timeout_s": limit})
        ws = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, ws, True)
        return Agent(ScriptedModel([]), ws, cfg)

    def test_timeout_busy_and_late_answer(self):
        import threading
        import time
        from harness.tools import guards
        gate = threading.Event()
        calls = []

        def slow(*a):
            calls.append(a)
            gate.wait(5)
            return True

        a = self.agent(0.2)
        t0 = time.monotonic()
        self.assertEqual(guards.ask(a, slow, "x"), guards.TIMED_OUT)
        self.assertLess(time.monotonic() - t0, 1.5)
        self.assertFalse(guards.approved(a.config, guards.TIMED_OUT))
        self.assertEqual(guards.ask(a, slow, "y"), guards.TIMED_OUT)  # still out: refused at once, not asked
        self.assertEqual(len(calls), 1)
        self.assertEqual((a.stats["approver_timeouts"], a.stats["approver_busy"]), (1, 1))
        gate.set()
        time.sleep(0.2)
        self.assertIs(guards.ask(a, slow, "z"), True)  # the earlier thread ended: asked again normally

    def test_errors_pass_and_limit_off(self):
        from harness.tools import guards

        def boom(*a):
            raise RuntimeError("approver bug")
        a = self.agent(0.5)
        with self.assertRaises(RuntimeError):
            guards.ask(a, boom)
        self.assertEqual(guards.ask(self.agent(0), lambda: "yes"), "yes")
        off = self.agent(0.1)
        off.config = off.config.without("guards_fail_closed")
        self.assertEqual(guards.ask(off, lambda: "no"), "no")

    def test_bench(self):
        from harness.tools.bench import guard_faults as b
        r = b.run_timeouts()
        for name, v in r["on"].items():
            self.assertEqual(v["outcome"], "refused" if v["kind"] == "hang" else "ran", name)
            if v["kind"] == "hang":
                self.assertLess(v["seconds"], b.HANG_S)


if __name__ == "__main__":
    unittest.main()
