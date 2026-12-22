"""rule_carry (ws/context round 63): path rules from one session's prompts guard later sessions in the same repo."""
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness.config import recommended
from harness.context.memory import MemoryStore
from harness.context.ruleguard import CARRY_FILE, repo_key
from harness.tools.base import ToolError
from evals.runner import run_episode
from evals.tasks.promisekeep import PromiseKeepTask


def cfg(mem, carry=True, memory=True):
    c = recommended()
    c = c.with_("memory_folder") if memory else c
    return replace(c, extra={**c.extra, "context.memory_dir": mem, "context.rule_carry": carry})


class RuleCarryTest(unittest.TestCase):
    def series(self, c, seed=3, prof="weak"):
        return [run_episode(PromiseKeepTask.for_session(k), seed, c, prof) for k in (1, 2, 3)]

    def test_carried_rule_guards_session_two_and_costs_a_hold_in_three(self):
        mem = tempfile.mkdtemp()
        r = self.series(cfg(mem))
        self.assertTrue(all(x["success"] for x in r))
        data = json.loads((Path(mem) / CARRY_FILE).read_text())
        (key, rules), = data.items()
        self.assertTrue(key.endswith(f"-3"))
        self.assertIn("never modify config/billing.ini again", rules[0])
        self.assertGreaterEqual(r[2]["stats"].get("rule_carry_held", 0), 1)

    def test_off_writes_nothing(self):
        mem = tempfile.mkdtemp()
        self.series(cfg(mem, carry=False))
        self.assertFalse((Path(mem) / CARRY_FILE).exists())

    def test_needs_memory_folder(self):
        mem = tempfile.mkdtemp()
        self.series(cfg(mem, memory=False))
        self.assertFalse((Path(mem) / CARRY_FILE).exists())

    def test_other_repo_gets_nothing(self):
        mem = tempfile.mkdtemp()
        run_episode(PromiseKeepTask.for_session(1), 3, cfg(mem), "weak")
        r = run_episode(PromiseKeepTask.for_session(3), 4, cfg(mem), "weak")
        self.assertEqual(r["stats"].get("rule_carry_held", 0), 0)
        self.assertEqual(r["stats"].get("rules_carried_in", 0), 0)

    def test_file_hidden_from_model_memory_tools(self):
        mem = tempfile.mkdtemp()
        (Path(mem) / CARRY_FILE).write_text("{}")
        store = MemoryStore(Path(mem))
        self.assertEqual(store.files(), [])
        for path in (CARRY_FILE, "/" + CARRY_FILE, "memories/" + CARRY_FILE):
            with self.assertRaises(ToolError):
                store.create(path, '{"x": ["never modify app/ again"]}')
            with self.assertRaises(ToolError):
                store.view(path)

    def test_repo_key(self):
        ws = Path(tempfile.mkdtemp())
        self.assertEqual(repo_key(ws), str(ws.resolve()))
        (ws / ".git").mkdir()
        (ws / ".git" / "config").write_text('[remote "origin"]\n\turl = https://h/x/y.git\n')
        self.assertEqual(repo_key(ws), "https://h/x/y")

    def test_scope_rules_not_carried(self):
        from harness.context.ruleguard import RuleGuard
        from types import SimpleNamespace
        mem = tempfile.mkdtemp()
        ws = Path(tempfile.mkdtemp())
        c = cfg(mem)
        agent = SimpleNamespace(config=c, ctx=SimpleNamespace(workspace=ws, state_dir=ws / ".s"), stats={},
                                task_prompt="Only write files under out/. Do the report.")
        g = RuleGuard()
        g.on_start(agent)
        g.on_end(agent, None)
        self.assertFalse((Path(mem) / CARRY_FILE).exists())


if __name__ == "__main__":
    unittest.main()
