"""Lead round 29: per-call prompt-cache ledger (Frames, arXiv 2612.25352). One row per model call with the
tokens read and written as billed, plus the tokens re-written because an already-cached block changed."""
from __future__ import annotations

import unittest

from harness import Agent
from harness.agent import SimClock
from harness.cache import CacheSimulator
from harness.config import HarnessConfig
from harness.models.scripted import ScriptedModel, call
from harness.types import Message, ModelRequest, ModelResponse, Usage
from tests.test_harness import ws


class Sim(unittest.TestCase):
    def test_last_row_names_the_first_changed_block(self):
        c = CacheSimulator()
        a = ModelRequest(system="s1", messages=[Message("user", "hello")], tools=[])
        c.account(a)
        self.assertEqual(c.last["rewritten"], 0)
        self.assertIsNone(c.last["break"])
        b = ModelRequest(system="s1", messages=[Message("user", "hello"), Message("assistant", "hi")], tools=[])
        c.account(b)
        self.assertEqual((c.last["rewritten"], c.last["break"]), (0, None))  # appending is not a break
        d = ModelRequest(system="s2 changed", messages=[Message("user", "hello"), Message("assistant", "hi")], tools=[])
        c.account(d)
        self.assertGreater(c.last["rewritten"], 0)
        self.assertEqual(c.last["break"], "system")
        self.assertEqual(c.last["read"], 0)


class Agent_(unittest.TestCase):
    def _run(self, model, change=None):
        a = Agent(model, ws({}), HarnessConfig.full(), clock=SimClock())
        if change:
            a.ctx.task_hooks["after_tool"] = lambda n, args, out: change(a)
        return a, a.run("t")

    def test_one_row_per_call_and_rows_add_up_to_usage(self):
        script = [ModelResponse("", [call("bash", command="echo 1")]),
                  ModelResponse("", [call("bash", command="echo 2")]), "done"]
        a, res = self._run(ScriptedModel(script))
        rows = res.stats["cache_ledger"]
        self.assertEqual(len(rows), res.stats["model_calls"])
        self.assertEqual(sum(r["read"] for r in rows), a.usage.cache_read_tokens)
        self.assertEqual(sum(r["write"] for r in rows), a.usage.cache_write_tokens)
        self.assertEqual(res.stats.get("cache_resets", 0), 0)

    def test_a_changed_system_prompt_is_counted_as_a_reset(self):
        script = [ModelResponse("", [call("bash", command="echo 1")]), "done"]

        def change(a):
            a.system_extra = "a line added mid-run"

        a, res = self._run(ScriptedModel(script), change)
        rows = res.stats["cache_ledger"]
        broke = [r for r in rows if r["rewritten"]]
        self.assertEqual(len(broke), res.stats["cache_resets"])
        self.assertGreaterEqual(res.stats["cache_resets"], 1)
        self.assertEqual(broke[0]["break"], "system")
        self.assertEqual(res.stats["cache_rewritten_tokens"], sum(r["rewritten"] for r in broke))

    def test_provider_numbers_are_kept_and_the_break_still_attributed(self):
        class Reporting(ScriptedModel):
            def complete(self, req):
                r = super().complete(req)
                r.usage = Usage(input_tokens=7, cache_read_tokens=100, cache_write_tokens=5,
                                output_tokens=r.usage.output_tokens)
                return r

        script = [ModelResponse("", [call("bash", command="echo 1")]), "done"]

        def change(a):
            a.system_extra = "a line added mid-run"

        a, res = self._run(Reporting(script), change)
        rows = res.stats["cache_ledger"]
        self.assertTrue(all((r["read"], r["write"], r["uncached"]) == (100, 5, 7) for r in rows))
        self.assertEqual(rows[1]["break"], "system")


if __name__ == "__main__":
    unittest.main()
