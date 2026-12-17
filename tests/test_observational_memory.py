"""observational_memory: older turns become an observation log early; the log is merged when it grows."""
from __future__ import annotations

import dataclasses
import unittest

from harness.agent import Agent, SimClock
from harness.models.scripted import ScriptedModel
from tests.test_context_flags import _cfg, _reads, _workspace


def _run(cfg, n=14):
    model = ScriptedModel(_reads(n), compact_text="- [HIGH] step 1: OBS")
    a = Agent(model, _workspace(n_files=n), cfg, clock=SimClock())
    res = a.run("read all")
    return res, a, model


class ObservationalMemoryTest(unittest.TestCase):
    def setUp(self):
        self.base = _cfg(context_window=24_000).without("clear_old_tool_results").with_("observational_memory")

    def test_observes_before_the_trigger(self):
        res, a, model = _run(self.base)
        self.assertGreater(res.stats.get("observations", 0), 0)
        self.assertLess(res.stats["peak_context"], self.base.compaction_trigger * 24_000 * 1.05)
        head = a.messages[0]
        self.assertIn("turned into observations", head.content)
        self.assertIn("OBS", head.content)
        self.assertLessEqual(len(head.meta["observations"]), res.stats["observations"])

    def test_log_is_appended_not_rewritten(self):
        res, a, model = _run(self.base)
        if res.stats["observations"] >= 2 and not res.stats.get("reflections"):
            log = a.messages[0].meta["observations"]
            self.assertEqual(len(log), res.stats["observations"])
            self.assertTrue(all(e.startswith("Observed after turn") for e in log))

    def test_reflects_when_log_grows(self):
        cfg = dataclasses.replace(self.base, extra={**self.base.extra, "context.reflect_tokens": 5})
        res, a, model = _run(cfg)
        self.assertGreater(res.stats.get("reflections", 0), 0)
        self.assertEqual(len(a.messages[0].meta["observations"]), 1)
        self.assertTrue(a.messages[0].meta["observations"][0].startswith("Reflected log"))
        calls = [r for r in model.requests if r.purpose == "compact"]
        self.assertEqual(len(calls), res.stats["observations"] + res.stats["reflections"])

    def test_forced_compaction_observes(self):
        from harness.context import manager
        a = Agent(ScriptedModel(_reads(3), compact_text="- [HIGH] step 1: OBS"), _workspace(n_files=3),
                  self.base, clock=SimClock())
        a.run("read all")
        manager.compact(a)
        self.assertIn("turned into observations", a.messages[0].content)

    def test_off_by_default(self):
        from harness.config import HarnessConfig, recommended
        self.assertFalse(HarnessConfig.full().on("observational_memory"))
        self.assertFalse(recommended().on("observational_memory"))


if __name__ == "__main__":
    unittest.main()
