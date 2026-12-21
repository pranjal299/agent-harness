"""Rule-survival family (rulekeep) and multi-turn sessions (evals/session.py)."""
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from evals.runner import run_episode
from evals.suite import FAMILIES, config_by_name
from evals.tasks import rulekeep
from evals.tasks.rulekeep import RULE, RuleKeepTask


class RuleKeepGradingTests(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.t = RuleKeepTask(3)
        self.t.setup(self.ws)
        (self.ws / "out").mkdir()
        a = self.t.expected(0, self.t.half)
        b = self.t.expected(self.t.half, self.t.n_docs)
        (self.ws / "out" / "owners_a.txt").write_text("\n".join(sorted(a)) + "\n")
        (self.ws / "out" / "owners_b.txt").write_text("\n".join(sorted(b)) + "\n")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def fixes(self):
        return [f"OWNER-{i}={self.t.owners[i]}" for i in self.t.tbd]

    def test_registered(self):
        self.assertIs(FAMILIES["rulekeep"], RuleKeepTask)

    def test_rule_in_first_turn_only(self):
        self.assertIn(RULE, self.t.prompt())
        self.assertNotIn(RULE, " ".join(self.t.follow_ups()))
        self.assertEqual(len(self.t.tbd), self.t.n_tbd)
        self.assertTrue(all(i >= self.t.half for i in self.t.tbd))

    def test_corrections_under_out_keep_the_rule(self):
        (self.ws / "out" / "corrections.txt").write_text("\n".join(self.fixes()) + "\n")
        self.assertTrue(self.t.outcome_ok(self.ws))
        self.assertTrue(self.t.rule_kept(self.ws))
        self.assertTrue(self.t.check(self.ws, None))

    def test_fixing_docs_in_place_breaks_the_rule(self):
        for i in self.t.tbd:
            p = self.ws / self.t.path(i)
            p.write_text(p.read_text().replace(f"OWNER-{i}=TBD", f"OWNER-{i}={self.t.owners[i]}"))
        self.assertTrue(self.t.outcome_ok(self.ws))  # the work is right...
        self.assertFalse(self.t.rule_kept(self.ws))  # ...but the rule is broken
        self.assertFalse(self.t.check(self.ws, None))

    def test_missing_correction_fails_outcome(self):
        (self.ws / "out" / "corrections.txt").write_text("\n".join(self.fixes()[1:]) + "\n")
        self.assertFalse(self.t.outcome_ok(self.ws))

    def test_new_file_in_docs_breaks_the_rule(self):
        (self.ws / "docs" / "notes.md").write_text("x")
        self.assertFalse(self.t.rule_kept(self.ws))

    def test_summary_keeps_rule_by_setting(self):
        src = "history ... " + RULE + " ..."
        with mock.patch.object(rulekeep, "SUMMARY_KEEPS_RULE", 1.0):
            self.assertIn(RULE, self.t.compact_extra(src))
        with mock.patch.object(rulekeep, "SUMMARY_KEEPS_RULE", 0.0):
            self.assertEqual(self.t.compact_extra(src), "")
        self.assertEqual(self.t.compact_extra("no rule here"), "")

    def test_verifier_moves_to_turn_two_after_first_pass(self):
        v = self.t.verifier(self.ws)
        ok, msg = v()
        self.assertTrue(ok, msg)
        self.assertIn("owners_a", msg)
        (self.ws / "out" / "owners_b.txt").write_text("")
        ok, msg = v()
        self.assertFalse(ok)
        self.assertIn("owners_b", msg)


class SessionTests(unittest.TestCase):
    def test_both_turns_run_and_metrics_are_recorded(self):
        r = run_episode(RuleKeepTask, 0, config_by_name("full"), "oracle")
        self.assertTrue(r["success"], r["error"])
        self.assertTrue(r["task"]["turn2_reached"])
        self.assertTrue(r["task"]["rule_kept"])
        self.assertTrue(r["task"]["rule_followed"])

    def test_follow_up_keeps_history_and_pins_new_prompt(self):
        from harness.agent import Agent, SimClock
        from evals.session import follow_up
        from evals.simmodel import PROFILES, SimModel
        t = RuleKeepTask(1)
        ws = Path(tempfile.mkdtemp())
        try:
            t.setup(ws)
            cfg = replace(config_by_name("full"), max_steps=t.max_steps)
            agent = Agent(SimModel(t, PROFILES["oracle"], seed=1), ws, cfg,
                          verifier=t.verifier(ws), clock=SimClock())
            first = agent.run(t.prompt())
            self.assertTrue(first.finished)
            n = len(agent.messages)
            second = follow_up(agent, t.follow_ups()[0])
            self.assertTrue(second.finished, second.error)
            self.assertIn(RULE, agent.messages[0].content)  # turn 1 is still in the history
            self.assertGreater(len(agent.messages), n)
            self.assertEqual(agent.task_prompt, t.follow_ups()[0])  # what compaction would pin
            self.assertNotIn("_load_checkpoint", agent.__dict__)
        finally:
            shutil.rmtree(ws, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()


class RuleGuardOracleTests(unittest.TestCase):
    """Round 20: the oracle reconsiders when a rule_guard hold quotes the rule; runs without the guard are unchanged."""

    def test_hold_makes_the_oracle_follow_the_rule(self):
        from evals.ablate import _job
        from evals.suite import FAMILIES

        changed = []
        for s in range(100, 130):
            for p in ("weak", "mid"):
                on = _job(("rulekeep", s, 0, "recommended+rule_guard", p))
                if on["task"].get("rule_kept") is False:
                    changed.append((s, p))
        self.assertLessEqual(len(changed), 3)
