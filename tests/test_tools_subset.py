"""tool_subset (tools round 107): a fixed, smaller tool list picked from earlier runs' calls."""
import shutil
import tempfile
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import subset
from harness.types import ToolCall


def cfg(keep):
    base = HarnessConfig.full()
    return replace(base, extra={**base.extra, "tool_subset.keep": keep})


class PickTest(unittest.TestCase):
    def test_pick_adds_dependencies_and_finish(self):
        self.assertEqual(subset.pick(Counter({"edit_file": 3, "bash": 1})), ["bash", "edit_file", "finish", "read_file"])
        self.assertEqual(subset.pick(Counter({"undo_edit": 1})), ["edit_file", "finish", "read_file", "undo_edit"])
        self.assertEqual(subset.pick(Counter({"bash": 1, "grep": 5}), min_calls=2), ["finish", "grep"])

    def test_calls_from(self):
        self.assertEqual(subset.calls_from([{"calls": {"a": 1}}, {"calls": {"a": 2, "b": 1}}]), Counter(a=3, b=1))

    def test_adopt(self):
        full = [{"task": "t1", "success": True, "cost": 1.0}, {"task": "t2", "success": False, "cost": 1.0}]
        ok, _ = subset.adopt(full, [{"task": "t1", "success": True, "cost": 0.8}, {"task": "t2", "success": True, "cost": 1.0}])
        self.assertTrue(ok)
        ok, why = subset.adopt(full, [{"task": "t1", "success": False, "cost": 0.1}, {"task": "t2", "success": True, "cost": 0.1}])
        self.assertFalse(ok)
        self.assertIn("t1", why)
        ok, why = subset.adopt(full, [dict(f) for f in full])
        self.assertFalse(ok)
        self.assertIn("not cheaper", why)


class MiddlewareTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def agent(self, c):
        a = Agent(ScriptedModel([]), self.ws, c)
        for m in a.middleware:
            m.on_start(a)
        return a

    def test_inert_without_list(self):
        a = self.agent(HarnessConfig.full())
        self.assertIn("grep", [t.name for t in a.registry.visible()])
        self.assertEqual(a.registry.hidden, set())

    def test_leaves_out_and_refuses(self):
        a = self.agent(cfg(["read_file", "edit*"]))
        names = [t.name for t in a.registry.visible()]
        self.assertEqual(sorted(names), ["edit_file", "finish", "read_file"])
        (self.ws / "x.txt").write_text("hi\n")
        _, out, _ = a._execute_call(ToolCall("c", "bash", {"command": "echo hi"}))
        self.assertIn("not offered in this setup", str(out))
        self.assertIn("read_file", str(out))
        self.assertEqual(a.stats.get("left_out_tool_calls"), 1)
        _, out, err = a._execute_call(ToolCall("c", "read_file", {"path": "x.txt"}))
        self.assertFalse(err)
        self.assertIn("hi", str(out))

    def test_comma_string_and_flag_off(self):
        a = self.agent(cfg("bash, grep"))
        self.assertEqual(sorted(t.name for t in a.registry.visible()), ["bash", "finish", "grep"])
        a = self.agent(cfg(["bash"]).without("tool_subset"))
        self.assertIn("grep", [t.name for t in a.registry.visible()])

    def test_offered_list_is_fixed(self):
        a = self.agent(cfg(["bash"]))
        first = [t.name for t in a.registry.visible()]
        a._execute_call(ToolCall("c", "grep", {"pattern": "x"}))
        self.assertEqual([t.name for t in a.registry.visible()], first)


class RunnerTest(unittest.TestCase):
    def test_bench_job_runs(self):
        # Regression: the fixed-path mkdtemp in the tools ablation runner broke every episode once autorun
        # (round 96) called mkdtemp(dir=...). One small job must run with no harness bug, full and subset.
        from harness.tools.bench import tool_subset as b
        rows = b._job(("planmaze", 0, "strong", [("full", None), ("sub", ["bash", "read_file", "todo_write"])]))
        self.assertEqual([r["bug"] for r in rows], [False, False])
        self.assertTrue(rows[0]["calls"])


if __name__ == "__main__":
    unittest.main()
