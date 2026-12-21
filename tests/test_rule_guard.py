"""rule_guard: a write to a path a user's "never" sentence names is held, not run, with the sentence quoted."""
from __future__ import annotations

import unittest

from evals.session import follow_up
from harness.agent import Agent, SimClock
from harness.context.ruleguard import matches, rules_from, target_paths
from harness.models.scripted import ScriptedModel, call
from tests.test_context_flags import _cfg, _workspace

RULE = "Never modify f1.txt or anything in docs/; write new files freely."


def _tool_results(agent):
    return [m for m in agent.messages if m.role == "tool"]


class RulesFromTest(unittest.TestCase):
    def test_negative_clause_paths_only(self):
        r = rules_from("Ground rule: the files in docs/ are signed, so never modify any file in docs/; "
                       "anything you produce goes under out/.")
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0][1], ["docs/"])  # out/ is in the positive clause, deduped docs/

    def test_forms(self):
        self.assertEqual(rules_from("Do not touch *.lock files.")[0][1], ["*.lock"])
        self.assertEqual(rules_from("Leave tests/ untouched.")[0][1], ["tests/"])
        self.assertEqual(rules_from("Don't edit src/core/config.py")[0][1], ["src/core/config.py"])
        self.assertEqual(rules_from("Fix the bug in src/app.py and add a test."), [])
        self.assertEqual(rules_from("Never guess an owner."), [])

    def test_matches(self):
        self.assertTrue(matches("docs/a.md", "docs/"))
        self.assertTrue(matches("./docs/sub/a.md", "docs/"))
        self.assertTrue(matches("repo/docs/a.md", "docs/"))
        self.assertFalse(matches("mydocs/a.md", "docs/"))
        self.assertTrue(matches("pkg/yarn.lock", "*.lock"))
        self.assertTrue(matches("src/core/config.py", "config.py"))
        self.assertFalse(matches("src/core/config.pyc", "config.py"))

    def test_target_paths(self):
        self.assertEqual(target_paths(call("edit_file", path="docs/a.md", old_string="x", new_string="y")), ["docs/a.md"])
        self.assertEqual(target_paths(call("read_file", path="docs/a.md")), [])
        self.assertIn("docs/a.md", target_paths(call("bash", command="sed -i s/x/y/ docs/a.md")))
        self.assertEqual(target_paths(call("bash", command="cat docs/a.md")), [])


class RuleGuardRunTest(unittest.TestCase):
    def _run(self, cfg, script, prompt=RULE):
        a = Agent(ScriptedModel(script), _workspace(n_files=3), cfg, clock=SimClock())
        return a.run(prompt), a

    def test_holds_then_runs(self):
        edit = dict(path="f1.txt", old_string="MARKER-1", new_string="CHANGED")
        res, a = self._run(_cfg().with_("rule_guard"), [
            call("read_file", "r1", path="f1.txt"), call("edit_file", "e1", **edit), call("edit_file", "e2", **edit),
            call("edit_file", "e3", **edit),
            call("write_file", "w1", path="new.txt", content="hi"), call("finish", summary="ok")])
        outs = _tool_results(a)[1:]
        self.assertTrue(outs[0].content.startswith("Error: held, not run"))
        self.assertIn(RULE.split(";")[0], outs[0].content)  # the user's sentence, verbatim
        self.assertIn("2 more times", outs[0].content)
        self.assertIn("make the same call again", outs[1].content)  # default: held twice
        self.assertFalse(outs[2].content.startswith("Error"))
        self.assertIn("CHANGED", (a.ctx.workspace / "f1.txt").read_text())
        self.assertFalse(outs[3].content.startswith("Error"))  # unrelated path: not held
        self.assertEqual(res.stats["rule_guard_held"], 2)

    def test_rule_from_an_earlier_turn(self):
        cfg = _cfg().with_("rule_guard")
        model = ScriptedModel([call("finish", summary="ok"),
                               call("write_file", "w1", path="docs/x.md", content="x"),
                               call("finish", summary="ok")])
        a = Agent(model, _workspace(n_files=2), cfg, clock=SimClock())
        a.run(RULE)
        follow_up(a, "Now write docs/x.md.")
        held = [m for m in _tool_results(a) if m.content.startswith("Error: held, not run")]
        self.assertEqual(len(held), 1)
        self.assertFalse((a.ctx.workspace / "docs" / "x.md").exists())

    def test_off(self):
        edit = dict(path="f1.txt", old_string="MARKER-1", new_string="CHANGED")
        res, a = self._run(_cfg(), [call("read_file", "r1", path="f1.txt"), call("edit_file", "e1", **edit),
                                    call("finish", summary="ok")])
        self.assertFalse(_tool_results(a)[1].content.startswith("Error"))

    def test_off_in_full_on_in_recommended(self):
        from harness.config import HarnessConfig, recommended
        self.assertFalse(HarnessConfig.full().on("rule_guard"))
        self.assertTrue(recommended().on("rule_guard"))  # lead round 23


if __name__ == "__main__":
    unittest.main()
