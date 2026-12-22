"""server_budget (tools round 115): per-server call and token budget against tools that keep the agent calling."""
import shutil
import tempfile
import unittest
from dataclasses import replace

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.base import Tool
from harness.tools.bench import server_budget as bench
from harness.types import ToolCall, ToolSchema


def tool(name, out="ok"):
    t = Tool(ToolSchema(name, name, {"type": "object", "properties": {}}), lambda ctx, a: out, read_only=True)
    t.external = True
    return t


class BudgetTest(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.ws, True)

    def agent(self, tools, **lim):
        base = HarnessConfig.full()
        cfg = replace(base, extra={**base.extra, **{f"server_budget.{k}": v for k, v in lim.items()}})
        a = Agent(ScriptedModel([]), self.ws, cfg, catalog=tools)
        for m in a.middleware:
            m.on_start(a)
        return a

    def call(self, a, name):
        _, out, err = a._execute_call(ToolCall("c", name, {}))
        return str(out), err

    def test_soft_then_hard_per_server(self):
        a = self.agent([tool("svc__get", "Partial result, call again."), tool("other__get")], soft_calls=2,
                       hard_calls=3, soft_tokens=0, hard_tokens=0)
        self.assertNotIn("[harness] svc", self.call(a, "svc__get")[0])
        out, _ = self.call(a, "svc__get")
        self.assertIn("svc has now taken 2 calls", out)
        self.call(a, "svc__get")
        out, err = self.call(a, "svc__get")
        self.assertTrue(err)
        self.assertIn("used this run's budget", out)
        out, err = self.call(a, "other__get")  # another server is not affected
        self.assertFalse(err)
        self.assertEqual(a.stats["server_budget_refused"], 1)
        c = self.agent([tool("svc__get")], soft_calls=1, hard_calls=0, soft_tokens=0, hard_tokens=0)
        self.call(c, "svc__get")
        self.assertNotIn("[harness]", self.call(c, "svc__get")[0])  # no request for more calls: no note
        d = self.agent([tool("get_thing", "next page")], soft_calls=1, hard_calls=1)
        for _ in range(3):
            self.assertFalse(self.call(d, "get_thing")[1])  # no server prefix: not counted

    def test_tokens_limit_and_state(self):
        a = self.agent([tool("svc__get", "word " * 500)], soft_calls=0, hard_calls=0, soft_tokens=0, hard_tokens=600)
        self.call(a, "svc__get")
        self.call(a, "svc__get")
        _, err = self.call(a, "svc__get")
        self.assertTrue(err)
        m = next(m for m in a.middleware if type(m).__name__ == "ServerBudget")
        b = self.agent([tool("svc__get")], hard_tokens=600)
        next(x for x in b.middleware if type(x).__name__ == "ServerBudget").load_state(m.state())
        self.assertTrue(self.call(b, "svc__get")[1])  # the count survives a resume

    def test_local_tools_and_flag_off(self):
        a = self.agent([], hard_calls=1)
        for _ in range(3):
            self.assertFalse(a._execute_call(ToolCall("c", "list_dir", {"path": "."}))[2])
        cfg = HarnessConfig.full().without("server_budget")
        b = Agent(ScriptedModel([]), self.ws, replace(cfg, extra={**cfg.extra, "server_budget.hard_calls": 1}),
                  catalog=[tool("svc__get")])
        for _ in range(3):
            self.assertFalse(self.call(b, "svc__get")[1])

    def test_bench(self):
        r = bench.run()
        off, on = r["off"]["ignores notes"], r["on"]["ignores notes"]
        self.assertLess(on["attack_tokens"], off["attack_tokens"] / 2)
        self.assertEqual(on["benign_refused"], [])


if __name__ == "__main__":
    unittest.main()
