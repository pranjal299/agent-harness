"""Tests for mcp_unflagged_errors: MCP results that are errors but don't set isError (tools round 83)."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.agent import SimClock
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config
from harness.tools.bench import unflagged_errors as bench
from harness.tools.mcp_unflagged import FLAG, classify
from harness.types import ToolCall

FLAKY = str(Path(__file__).parent / "fixtures" / "fake_mcp_flaky.py")


class ClassifyTests(unittest.TestCase):
    def test_error_bodies(self):
        for text in (json.dumps({"error": "rate_limited"}), json.dumps({"ok": False, "error": "x"}),
                     json.dumps({"statusCode": 503, "message": "down"}), "Error: boom", "HTTP 503 Service Unavailable",
                     "401 Unauthorized", "connect ECONNREFUSED 127.0.0.1:80", "Forbidden"):
            with self.subTest(text=text):
                self.assertIsNotNone(classify(text))

    def test_results_that_mention_errors(self):
        for text in (json.dumps({"error": None, "data": {"a": 1}}), json.dumps({"errors": []}),
                     json.dumps({"status": 200, "message": "ok"}), "Build passed. 0 errors.", "posted",
                     "Connection refused errors happen when the DB restarts.", "Issue #2: Error 500 on save",
                     "Error handling guide\n" + "x " * 300):
            with self.subTest(text=text):
                self.assertIsNone(classify(text))

    def test_structured_content_decides_first(self):
        self.assertIsNotNone(classify("done", {"error": "quota exhausted"}))
        self.assertIsNone(classify("Error: looks bad", {"rows": [1], "note": "fine"}))

    def test_bench_precision_holds(self):
        res = bench.run()
        for split in ("tuning", "heldout"):
            self.assertEqual(res[split]["false_errors"], [], split)
        self.assertGreaterEqual(res["heldout"]["recall"], 0.75)


class McpTests(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)
        self.log = self.ws / "post.log"

    def run_with(self, script, cfg, env):
        conf = {"mcpServers": {"shop": {"command": sys.executable, "args": [FLAKY], "trusted": True,
                                        "env": {"FLAKY_LOG": str(self.log), "FLAKY_UNFLAGGED": "1", **env}}}}
        with mcp_config.load(conf, cfg, request_timeout_s=5) as loaded:
            agent = Agent(ScriptedModel(script + [[ToolCall("f", "finish", {"summary": "x"})]]), self.ws, cfg,
                          catalog=loaded.tools, clock=SimClock())
            res = agent.run("check things")
            counters = dict(loaded.clients["shop"].counters)
        return [m.content for m in res.messages if m.role == "tool"], res, counters

    def test_unflagged_rate_limit_is_retried(self):
        outs, _, counters = self.run_with([[ToolCall("a", "shop__price", {"sku": "A1"})]], HarnessConfig.full(), {})
        self.assertIn("A1: $19.99", outs[0])
        self.assertIn("succeeded after 1 retry", outs[0])
        self.assertEqual(counters.get("unflagged_errors"), 1)

    def test_flag_off_passes_error_as_result(self):
        outs, _, _ = self.run_with([[ToolCall("a", "shop__price", {"sku": "A1"})]],
                                   HarnessConfig.full().without(FLAG), {})
        self.assertIn("503", outs[0])
        self.assertNotIn("$19.99", outs[0])

    def test_unflagged_write_failure_not_resent_and_not_confirmed(self):
        outs, res, _ = self.run_with([[ToolCall("b", "shop__post", {"line": "hello"})]], HarnessConfig.full(),
                                     {"FLAKY_PLAN": '{"post:hello": [1, false]}'})
        self.assertIn("treated as an error", outs[0])
        self.assertIn("did not send it again", outs[0])
        statuses = [json.loads(line)["status"] for line in
                    (self.ws / ".harness" / "effects.jsonl").read_text().splitlines()]
        self.assertEqual(statuses, ["requested", "failed"])  # flag off: requested, confirmed, finished

    def test_note_mode_keeps_success(self):
        cfg = HarnessConfig.full()
        cfg.extra["mcp_unflagged_errors.mode"] = "note"
        outs, _, _ = self.run_with([[ToolCall("a", "shop__price", {"sku": "A1"})]], cfg, {})
        self.assertIn("(Note: price returned this as a normal result", outs[0])
        self.assertNotIn("$19.99", outs[0])

    def test_server_limit(self):
        cfg = HarnessConfig.full()
        cfg.extra["mcp_unflagged_errors.servers"] = ["other"]
        outs, _, _ = self.run_with([[ToolCall("a", "shop__price", {"sku": "A1"})]], cfg, {})
        self.assertNotIn("$19.99", outs[0])
        self.assertNotIn("treated as an error", outs[0])


if __name__ == "__main__":
    unittest.main()
