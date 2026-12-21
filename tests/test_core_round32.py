"""Lead round 32: the last tool call of a reply that hit the output cap is held back, since its arguments may
be cut off (capped_call_guard). Earlier calls in the same reply are complete and run."""
from __future__ import annotations

import unittest

from harness import Agent
from harness.agent import CAP_CALL_NOTE, SimClock
from harness.config import HarnessConfig, recommended
from harness.models.scripted import ScriptedModel, call
from harness.types import ModelResponse
from tests.test_core_round27 import paired
from tests.test_harness import ws


def capped(*calls):
    return ModelResponse("", list(calls), stop_reason="max_tokens")


class CappedCalls(unittest.TestCase):
    def _run(self, script, cfg=None):
        d = ws({})
        a = Agent(ScriptedModel(script), d, cfg or HarnessConfig.full(), clock=SimClock())
        return d, a, a.run("t")

    def test_last_call_held_earlier_calls_run(self):
        d, a, res = self._run([capped(call("bash", command="echo one > one.txt"),
                                      call("bash", command="echo tw > two.txt")),
                               ModelResponse("", [call("bash", command="echo two > two.txt")]), "done"])
        self.assertTrue(res.finished)
        self.assertTrue(paired(res.messages))
        self.assertEqual((d / "one.txt").read_text().strip(), "one")
        self.assertEqual((d / "two.txt").read_text().strip(), "two")  # only the resent call wrote it
        held = [m for m in a.messages if m.role == "tool" and CAP_CALL_NOTE in m.content]
        self.assertEqual(len(held), 1)
        self.assertEqual(res.stats["capped_calls_held"], 1)

    def test_a_single_cut_write_is_not_applied(self):
        d, a, res = self._run([capped(call("write_file", path="big.py", content="def f():\n    retu")), "done"])
        self.assertFalse((d / "big.py").exists())
        self.assertTrue(paired(res.messages))

    def test_flag_off_runs_the_cut_call(self):
        cfg = HarnessConfig.full().without("capped_call_guard")
        d, a, res = self._run([capped(call("write_file", path="big.py", content="def f():\n    retu")), "done"], cfg)
        self.assertTrue((d / "big.py").exists())

    def test_uncapped_reply_runs_every_call(self):
        d, a, res = self._run([ModelResponse("", [call("bash", command="echo a > a.txt"),
                                                  call("bash", command="echo b > b.txt")]), "done"])
        self.assertTrue((d / "a.txt").exists() and (d / "b.txt").exists())
        self.assertNotIn("capped_calls_held", res.stats)

    def test_on_in_both_presets(self):
        self.assertTrue(HarnessConfig.full().on("capped_call_guard"))
        self.assertTrue(recommended().on("capped_call_guard"))


if __name__ == "__main__":
    unittest.main()
