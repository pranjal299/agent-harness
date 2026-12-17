"""Circuit breaker per MCP server (tools round 73, mcp_circuit_breaker)."""
import shutil
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config
from harness.tools.errors import classify
from harness.types import ToolCall

FLAKY = str(Path(__file__).parent / "fixtures" / "fake_mcp_flaky.py")


class BreakerTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    @contextmanager
    def agent(self, cfg=None, **env):
        cfg = cfg or HarnessConfig.full()
        conf = {"mcpServers": {"shop": {"command": sys.executable, "args": [FLAKY], "trusted": True,
                                        "env": {"FLAKY_LOG": str(self.ws / "log.txt"), **env}}}}
        with mcp_config.load(conf, cfg, request_timeout_s=5) as loaded:
            yield Agent(ScriptedModel([]), self.ws, cfg, catalog=loaded.tools, clock=SimClock())

    @staticmethod
    def call(a, name="shop__price", **args):
        return str(a._execute_call(ToolCall("c", name, args or ({"sku": "A1"} if name == "shop__price" else {})))[1])

    def test_opens_after_three_and_holds_every_tool(self):
        with self.agent(FLAKY_FAILS="99") as a:
            outs = [self.call(a) for _ in range(3)]
            self.assertNotIn("not taking calls", outs[2])
            held = self.call(a)
            other = self.call(a, "shop__log")
        self.assertIn("shop is not taking calls: its last 3 calls failed with temporary errors (503)", held)
        self.assertIn("not taking calls", other)
        self.assertEqual(a.stats.get("breaker_opened"), 1)
        self.assertEqual(a.stats.get("breaker_held"), 2)
        self.assertEqual(classify(held), "provider_error")

    def test_probe_after_cooldown_closes_on_success(self):
        with self.agent(FLAKY_FAILS="9") as a:  # 3 model calls x 3 sends fail, the 10th send works
            for _ in range(3):
                self.call(a)
            self.assertIn("not taking calls", self.call(a))
            a.clock.advance(31)
            out = self.call(a)
            again = self.call(a)
        self.assertIn("A1: $19.99", out)
        self.assertIn("A1: $19.99", again)
        self.assertEqual(a.stats.get("breaker_probes"), 1)
        self.assertEqual(a.stats.get("breaker_closed"), 1)

    def test_failed_probe_doubles_cooldown(self):
        with self.agent(FLAKY_FAILS="99") as a:
            for _ in range(3):
                self.call(a)
            a.clock.advance(31)
            probe = self.call(a)
            held = self.call(a)
        self.assertNotIn("not taking calls", probe)
        self.assertRegex(held, r"for (5[6-9]|60) s more")
        self.assertEqual(a.stats.get("breaker_opened"), 2)

    def test_lasting_errors_do_not_open(self):
        with self.agent(FLAKY_FAILS="99", FLAKY_MESSAGE="No product with that SKU") as a:
            outs = [self.call(a) for _ in range(5)]
        self.assertFalse(any("not taking calls" in o for o in outs))

    def test_success_resets_count(self):
        with self.agent(FLAKY_FAILS="6") as a:  # two failing model calls, then it works
            self.call(a)
            self.call(a)
            ok = self.call(a)
        self.assertIn("A1: $19.99", ok)
        self.assertIsNone(a.stats.get("breaker_opened"))

    def test_held_inside_run_code(self):
        with self.agent(FLAKY_FAILS="99") as a:
            for _ in range(3):
                self.call(a)
            out = self.call(a, "run_code", code="print(tools.shop__price(sku='B2'))")
        self.assertIn("not taking calls", out)

    def test_flag_off(self):
        with self.agent(HarnessConfig.full().without("mcp_circuit_breaker"), FLAKY_FAILS="99") as a:
            outs = [self.call(a) for _ in range(5)]
        self.assertFalse(any("not taking calls" in o for o in outs))

    def test_settings(self):
        cfg = HarnessConfig.full()
        cfg.extra["mcp_circuit_breaker.failures"] = 1
        cfg.extra["mcp_circuit_breaker.cooldown_s"] = 5
        with self.agent(cfg, FLAKY_FAILS="99") as a:
            self.call(a)
            held = self.call(a)
        self.assertIn("for 5 s more", held)


if __name__ == "__main__":
    unittest.main()
