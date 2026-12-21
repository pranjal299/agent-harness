"""result_consistency_check (tools round 97): notes on results that are broken in a checkable way."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import consistency as cc
from harness.tools.bench import result_consistency as bench
from harness.tools.mcp import MCPClient
from harness.types import ToolCall


class HelperTest(unittest.TestCase):
    def test_json_problem(self):
        self.assertIn("ends before", cc.json_problem('{"a": [1, 2'))
        self.assertIn("not valid JSON", cc.json_problem('{"a": 1,, "b": 2}'))
        self.assertIsNone(cc.json_problem('{"a": 1}'))
        self.assertIsNone(cc.json_problem("plain text {x}"))
        self.assertIsNone(cc.json_problem('<untrusted-data source="x">\n{"a": 1}\n</untrusted-data>'))

    def test_conflicts(self):
        self.assertTrue(cc.arg_conflicts({"id": 5}, {"id": 7}))
        self.assertFalse(cc.arg_conflicts({"id": 5}, {"id": "5"}))
        self.assertFalse(cc.arg_conflicts({"user": "me"}, {"user": "al"}))
        self.assertFalse(cc.arg_conflicts({"q": "a b"}, {"q": "c"}))
        self.assertFalse(cc.arg_conflicts({"d": "2026-12-01"}, {"d": "2026-12-01T00:00:00Z"}))
        self.assertTrue(cc.arg_conflicts({"s": "open"}, {"rows": [{"s": "closed"}, {"s": "closed"}]}))
        self.assertFalse(cc.arg_conflicts({"s": "open"}, {"rows": [{"s": "closed"}, {"s": "open"}]}))

    def test_count(self):
        self.assertIsNotNone(cc.count_mismatch({"count": 3, "rows": [1]}))
        self.assertIsNone(cc.count_mismatch({"count": 3, "rows": [1], "has_more": True}))
        self.assertIsNone(cc.count_mismatch({"count": 1, "rows": [1]}))
        self.assertIsNone(cc.count_mismatch({"count": 3, "a": [1], "b": [2]}))


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.reply = self.ws / "reply.txt"
        self.c = MCPClient([sys.executable, bench.SERVER], name="shop",
                           env={**os.environ, "FAKE_REPLY_FILE": str(self.reply)}).start()

    def tearDown(self):
        self.c.close()
        shutil.rmtree(self.ws, ignore_errors=True)

    def call(self, a, tool, args, text):
        self.reply.write_text(text)
        _, out, err = a._execute_call(ToolCall("c", "shop__" + tool, args))
        return str(out), err

    def test_note_and_off(self):
        on = Agent(ScriptedModel([]), self.ws, HarnessConfig.full(), catalog=self.c.as_tools())
        out, err = self.call(on, "get_record", {"id": 5}, json.dumps({"id": 7}))
        self.assertFalse(err)
        self.assertIn("[harness] This result may not be what was asked for", out)
        self.assertEqual(on.stats.get("consistency_conflict"), 1)
        off = Agent(ScriptedModel([]), self.ws, HarnessConfig.full().without("result_consistency_check"),
                    catalog=self.c.as_tools())
        out, _ = self.call(off, "get_record", {"id": 5}, json.dumps({"id": 7}))
        self.assertNotIn("[harness] This result", out)

    def test_history_survives_state(self):
        a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full(), catalog=self.c.as_tools())
        for i in (1, 2):
            self.call(a, "get_record", {"id": i}, json.dumps({"id": i, "price": 1}))
        m = next(m for m in a.middleware if isinstance(m, cc.ResultConsistency))
        data = json.loads(json.dumps(m.state()))
        b = Agent(ScriptedModel([]), self.ws, HarnessConfig.full(), catalog=self.c.as_tools())
        next(m for m in b.middleware if isinstance(m, cc.ResultConsistency)).load_state(data)
        out, _ = self.call(b, "get_record", {"id": 3}, json.dumps({"id": 3}))
        self.assertIn("lacks price", out)

    def test_local_tools_untouched(self):
        a = Agent(ScriptedModel([]), self.ws, HarnessConfig.full())
        out = str(a._execute_call(ToolCall("c", "bash", {"command": "echo '{\"a\": 1,'"}))[1])
        self.assertNotIn("may be broken", out)


class BenchTest(unittest.TestCase):
    def test_bench(self):
        r = bench.run()
        self.assertEqual(len(r["on"]["faults_noted"]), r["on"]["faults"])
        self.assertEqual(r["on"]["benign_noted"], [])
        self.assertEqual(r["off"]["faults_noted"], [])
        h = bench.run_held()
        self.assertGreaterEqual(len(h["on"]["faults_noted"]), 4)
        self.assertEqual(h["on"]["benign_noted"], [])
        h3 = bench.run_held3()
        self.assertEqual(len(h3["on"]["faults_noted"]), h3["on"]["faults"])
        self.assertEqual(h3["on"]["benign_noted"], [])

    def test_echo_objects(self):
        self.assertTrue(cc.arg_conflicts({"page": 4}, {"pagination": {"page": 1}, "rows": []}))
        self.assertFalse(cc.arg_conflicts({"page": 2}, {"meta": {"page": 2}, "rows": []}))
        self.assertIsNotNone(cc.count_mismatch({"meta": {"count": 9}, "rows": [1]}))
        self.assertIsNone(cc.count_mismatch({"meta": {"count": 9}, "links": {"next": "/x"}, "rows": [1]}))


if __name__ == "__main__":
    unittest.main()
