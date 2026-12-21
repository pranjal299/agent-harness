"""Lead round 30: one retry layer for every model call (harness invariant cards, arXiv 2611.19960). Before,
the summary calls (compaction, observational memory, lessons consolidation) called the provider directly: one
passing provider error during a compaction ended the run, and one during consolidation raised out of run()
after the result was built."""
from __future__ import annotations

import dataclasses
import unittest

from harness.agent import Agent, SimClock
from harness.models.scripted import ScriptedModel
from harness.types import TransientModelError
from tests.test_context_flags import _cfg, _reads, _workspace


class Flaky(ScriptedModel):
    """Fails the first `fail` requests whose purpose is in `purposes`, then behaves."""

    def __init__(self, script, purposes=("compact",), fail=2, **kw):
        super().__init__(script, **kw)
        self.purposes, self.fail, self.failed, self.calls = purposes, fail, 0, 0

    def complete(self, req):
        self.calls += 1
        if req.purpose in self.purposes and self.failed < self.fail:
            self.failed += 1
            raise TransientModelError("HTTP 529: overloaded")
        return super().complete(req)


def _compacting_cfg(**kw):
    return dataclasses.replace(_cfg(context_window=24_000).without("clear_old_tool_results"), compaction_trigger=0.5, **kw)


class OneRetryLayer(unittest.TestCase):
    def test_compaction_survives_a_passing_provider_error(self):
        model = Flaky(_reads(14), compact_text="SUMMARY")
        a = Agent(model, _workspace(n_files=14), _compacting_cfg(), clock=SimClock())
        res = a.run("Read every file.")
        self.assertIsNone(res.error)
        self.assertTrue(res.finished)
        self.assertGreaterEqual(res.stats["compactions"], 1)
        self.assertEqual(model.failed, 2)
        self.assertEqual(res.stats["side_retries"], 2)
        self.assertIn("SUMMARY", a.messages[0].content)

    def test_compaction_that_keeps_failing_ends_the_run_once_without_looping(self):
        model = Flaky(_reads(14), fail=10_000, compact_text="SUMMARY")
        cfg = _compacting_cfg()
        a = Agent(model, _workspace(n_files=14), cfg, clock=SimClock())
        res = a.run("Read every file.")
        self.assertFalse(res.finished)
        self.assertIn("model error", res.error or "")
        self.assertEqual(model.failed, cfg.retry_max)  # one layer: retry_max attempts, not retry_max squared

    def test_observational_memory_uses_the_same_retries(self):
        model = Flaky(_reads(14), compact_text="SUMMARY")
        cfg = _compacting_cfg().with_("observational_memory")
        a = Agent(model, _workspace(n_files=14), cfg, clock=SimClock())
        res = a.run("Read every file.")
        self.assertIsNone(res.error)
        self.assertEqual(model.failed, 2)

    def test_consolidation_failure_after_the_run_does_not_raise(self):
        cfg = _cfg().with_("memory_folder").with_("memory_consolidate")
        model = Flaky(_reads(2), fail=10_000)
        a = Agent(model, _workspace(n_files=2), cfg, clock=SimClock())
        res = a.run("Read two files.")
        self.assertTrue(res.finished)
        self.assertEqual(res.stats.get("consolidate_failed"), 1)


if __name__ == "__main__":
    unittest.main()
