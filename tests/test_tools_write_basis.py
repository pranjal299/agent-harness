"""write_basis_check (tools round 112): a write is checked against the read it rests on."""
import shutil
import tempfile
import unittest

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import basis
from harness.tools.bench import write_basis as bench
from harness.types import ToolCall


class HelperTest(unittest.TestCase):
    def test_matches_and_normalized(self):
        self.assertTrue(basis.matches({"id": 7}, {"id": 7, "status": "x"}))
        self.assertFalse(basis.matches({}, {"id": 7}))
        self.assertFalse(basis.matches({"id": 7}, {"id": "7"}))
        self.assertEqual(basis.normalized('{"a": 1, "fetched_at": 9, "b": {"request_id": "x", "c": 2}}'),
                         {"a": 1, "b": {"c": 2}})
        self.assertEqual(basis.normalized("plain"), "plain")

    def test_diff(self):
        d = basis.diff({"status": "open", "n": [1, 2]}, {"status": "closed", "n": [1, 3]})
        self.assertIn("status: 'open' -> 'closed'", d)
        self.assertIn("n[1]: 2 -> 3", d)


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.ws, True)

    def agent(self, cfg=None):
        tools, store, writes = bench._service()
        a = Agent(ScriptedModel([]), self.ws, cfg or HarnessConfig.full(), catalog=tools)
        for m in a.middleware:
            m.on_start(a)
        return a, store, writes

    def call(self, a, name, **args):
        _, out, err = a._execute_call(ToolCall("c", name, args))
        return str(out), err

    def test_stale_write_refused_then_allowed_after_change_seen(self):
        a, store, writes = self.agent()
        self.call(a, "shop__get_order", id=7)
        store["orders"][7]["status"] = "cancelled"
        out, err = self.call(a, "shop__update_order", id=7, status="refunded")
        self.assertTrue(err)
        self.assertIn("status: 'open' -> 'cancelled'", out)
        self.assertEqual(writes, [])
        out, err = self.call(a, "shop__update_order", id=7, status="refunded")  # the change was shown
        self.assertFalse(err)
        self.assertEqual(len(writes), 1)

    def test_deleted_record_hides_server_text(self):
        a, store, writes = self.agent()
        self.call(a, "shop__get_order", id=7)
        del store["orders"][7]
        out, err = self.call(a, "shop__update_order", id=7, status="x")
        self.assertTrue(err)
        self.assertIn("returns an error", out)
        self.assertNotIn("not found", out)

    def test_flag_off(self):
        a, store, writes = self.agent(HarnessConfig.full().without("write_basis_check"))
        self.call(a, "shop__get_order", id=7)
        store["orders"][7]["status"] = "cancelled"
        _, err = self.call(a, "shop__update_order", id=7, status="refunded")
        self.assertFalse(err)
        self.assertEqual(len(writes), 1)

    def test_bench(self):
        r = bench.run()
        self.assertEqual(r["on"]["stale_written"], [])
        self.assertEqual(r["on"]["benign_stopped"], [])
        self.assertGreaterEqual(len(r["off"]["stale_written"]), 3)
        h = bench.run_held()
        self.assertEqual((h["on"]["stale_written"], h["on"]["benign_stopped"]), ([], []))


if __name__ == "__main__":
    unittest.main()
