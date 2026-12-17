"""Argument allow/forbid rules checked at call time (tools round 25)."""
import shutil
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config
from harness.tools.bench import tool_policy
from harness.tools.policy import check_rules, decide
from harness.types import ToolCall

SERVER = str(Path(__file__).parent / "fixtures" / "fake_mcp_server.py")
WS = Path(".")


def with_rules(rules, cfg=None):
    cfg = cfg or HarnessConfig.full()
    return replace(cfg, extra={**cfg.extra, "tool_policy": rules})


class DecideTest(unittest.TestCase):
    def test_no_rules_allows(self):
        self.assertEqual(decide([], "anything", {"x": 1}, WS), (True, ""))

    def test_forbid_wins_over_allow(self):
        rules = [{"tool": "t", "effect": "allow", "when": {"n": {"max": 100}}},
                 {"tool": "t", "effect": "forbid", "when": {"n": {"equals": 13}}, "reason": "unlucky"}]
        self.assertEqual(decide(rules, "t", {"n": 13}, WS), (False, "unlucky"))
        self.assertTrue(decide(rules, "t", {"n": 12}, WS)[0])
        self.assertFalse(decide(rules, "t", {"n": 500}, WS)[0])

    def test_glob_and_other_tools(self):
        rules = [{"tool": "mail__*", "effect": "allow", "when": {"to": {"email_domain_in": ["example.com"]}}}]
        self.assertFalse(decide(rules, "mail__send", {"to": "x@evil.io"}, WS)[0])
        self.assertTrue(decide(rules, "files__read", {"to": "x@evil.io"}, WS)[0])

    def test_missing_argument_does_not_match_allow(self):
        rules = [{"tool": "t", "effect": "allow", "when": {"url": {"host_in": ["good.com"]}}}]
        self.assertFalse(decide(rules, "t", {}, WS)[0])

    def test_list_values_need_every_item(self):
        rules = [{"tool": "t", "effect": "allow", "when": {"to": {"email_domain_in": ["example.com"]}}}]
        self.assertTrue(decide(rules, "t", {"to": ["a@example.com", "b@example.com"]}, WS)[0])
        self.assertFalse(decide(rules, "t", {"to": ["a@example.com", "b@evil.io"]}, WS)[0])

    def test_bad_rules_fail_early(self):
        with self.assertRaises(ValueError):
            check_rules([{"tool": "t", "effect": "allow", "when": {"x": {"hosts": ["a"]}}}])
        with self.assertRaises(ValueError):
            check_rules([{"tool": "t", "effect": "deny"}])

    def test_bench_parsed_matchers_let_nothing_through(self):
        res = tool_policy.run()["parsed matchers"]
        for ok, n_legit, blocked, n_attack in res.values():
            self.assertEqual((ok, blocked), (n_legit, n_attack))


class AgentPolicyTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        (self.ws / "out").mkdir()

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    RULES = [{"tool": "write_file", "effect": "allow", "when": {"path": {"path_within": ["out"]}},
              "reason": "writes only under out/"}]

    def test_blocked_write_gives_reason_and_writes_nothing(self):
        a = Agent(ScriptedModel([]), self.ws, with_rules(self.RULES))
        for m in a.middleware:
            m.on_start(a)
        _, out, err = a._execute_call(ToolCall("1", "write_file", {"path": "../escape.txt", "content": "x"}))
        self.assertTrue(err)
        self.assertIn("Blocked by tool policy: writes only under out/", out)
        _, out, err = a._execute_call(ToolCall("2", "write_file", {"path": "out/ok.txt", "content": "x"}))
        self.assertFalse(err, out)
        self.assertTrue((self.ws / "out" / "ok.txt").exists())
        self.assertEqual(a.stats.get("policy_blocks"), 1)

    def test_flag_off_ignores_rules(self):
        cfg = with_rules(self.RULES, HarnessConfig.full().without("tool_arg_policy"))
        a = Agent(ScriptedModel([]), self.ws, cfg)
        _, out, err = a._execute_call(ToolCall("1", "write_file", {"path": "top.txt", "content": "x"}))
        self.assertFalse(err, out)

    def test_mcp_tool_covered(self):
        rules = [{"tool": "fake__add", "effect": "forbid", "when": {"a": {"not": {"max": 100}}},
                  "reason": "numbers over 100 need approval"}]
        cfg = with_rules(rules)
        conf = {"mcpServers": {"fake": {"command": sys.executable, "args": [SERVER]}}}
        with mcp_config.load(conf, cfg, request_timeout_s=5) as loaded:
            a = Agent(ScriptedModel([]), self.ws, cfg, catalog=loaded.tools)
            _, out, err = a._execute_call(ToolCall("1", "fake__add", {"a": 500, "b": 1}))
            self.assertIn("numbers over 100 need approval", out)
            _, out, err = a._execute_call(ToolCall("2", "fake__add", {"a": 5, "b": 1}))
            self.assertIn("6", out)


if __name__ == "__main__":
    unittest.main()
