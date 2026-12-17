"""Rules in the task survive compaction and reset word for word (Tübingen constraint-survival eval, arXiv 2610.31778:
rules that live only in the chat erode with each compaction). The harness takes no user messages mid-run, so the task
prompt is where every rule lives; this pins that both compaction paths re-attach it exactly."""
import unittest

from harness.agent import Agent, SimClock
from harness.models.scripted import ScriptedModel
from tests.test_context_flags import _cfg, _reads, _workspace

RULES = "Read every file.\nRULE-A: never edit f0.txt.\nRULE-B: answer in one line, citing MARKER ids."


class RuleSurvivalTest(unittest.TestCase):
    def _run(self, cfg):
        a = Agent(ScriptedModel(_reads(6)), _workspace(), cfg, clock=SimClock())
        res = a.run(RULES)
        return a, res

    def test_summary_compaction_keeps_the_task_rules(self):
        a, res = self._run(_cfg().without("clear_before_compact"))
        self.assertGreater(res.stats["compactions"], 0)
        self.assertIn(RULES, a.messages[0].content)

    def test_reset_keeps_the_task_rules(self):
        a, res = self._run(_cfg().without("clear_before_compact").with_("context_reset"))
        self.assertGreater(res.stats.get("resets", 0), 0)
        self.assertIn(RULES, a.messages[0].content)


if __name__ == "__main__":
    unittest.main()
