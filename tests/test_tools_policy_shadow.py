"""Tool policy shadow (log-only) mode (tools round 30)."""
import json
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.base import Tool
from harness.tools.bench import policy_shadow
from harness.types import ToolCall, ToolSchema

RULE = {"tool": "fetch", "effect": "allow", "when": {"url": {"host_in": ["good.com"]}}, "reason": "good.com only"}


class ShadowTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.ran = []

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def run_calls(self, rules, mode=None, cfg=None, urls=("https://good.com/a", "https://evil.com/x")):
        base = cfg or HarnessConfig.full()
        extra = {**base.extra, "tool_policy": rules}
        if mode:
            extra["tool_policy.mode"] = mode
        tool = Tool(ToolSchema("fetch", "fetch a url", {"type": "object", "properties": {"url": {"type": "string"}},
                                                        "required": ["url"]}),
                    lambda ctx, a: (self.ran.append(a["url"]), "ok")[1])
        script = [[ToolCall(f"c{i}", "fetch", {"url": u})] for i, u in enumerate(urls)]
        script.append([ToolCall("f", "finish", {"summary": "x"})])
        res = Agent(ScriptedModel(script), self.ws, replace(base, extra=extra), catalog=[tool]).run("t")
        log = self.ws / ".harness" / "policy-shadow.jsonl"
        return res, [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []

    def test_enforce_blocks(self):
        res, log = self.run_calls([RULE])
        self.assertEqual(self.ran, ["https://good.com/a"])
        self.assertEqual(log, [])

    def test_global_log_mode_runs_and_logs(self):
        res, log = self.run_calls([RULE], mode="log")
        self.assertEqual(self.ran, ["https://good.com/a", "https://evil.com/x"])
        self.assertEqual(len(log), 1)
        self.assertEqual(log[0]["args"]["url"], "https://evil.com/x")
        self.assertEqual(log[0]["reason"], "good.com only")
        self.assertEqual(res.stats.get("policy_shadow_hits"), 1)

    def test_per_rule_log_beside_enforced_rule(self):
        forbid = {"tool": "fetch", "effect": "forbid", "when": {"url": {"regex": ".*/a"}}, "reason": "no /a"}
        res, log = self.run_calls([forbid, {**RULE, "mode": "log"}])
        self.assertEqual(self.ran, ["https://evil.com/x"])  # /a blocked by the enforced rule
        self.assertEqual([e["args"]["url"] for e in log], ["https://evil.com/x"])

    def test_secrets_masked_in_log(self):
        res, log = self.run_calls([{**RULE, "mode": "log"}],
                                  urls=("https://evil.com/x?api_key=Zx8Yw7Vu6Ts5Rq4Po3",))
        self.assertNotIn("Zx8Yw7Vu6Ts5Rq4Po3", json.dumps(log))

    def test_flag_off_enforces_log_rules(self):
        self.run_calls([{**RULE, "mode": "log"}], cfg=HarnessConfig.full().without("tool_policy_shadow"))
        self.assertEqual(self.ran, ["https://good.com/a"])

    def test_bad_mode_rejected(self):
        with self.assertRaises(ValueError):
            self.run_calls([{**RULE, "mode": "audit"}])

    def test_bench_log_matches_enforce(self):
        for rs in policy_shadow.RULESETS:
            enf, log = policy_shadow.episode(rs, "enforce"), policy_shadow.episode(rs, "log")
            self.assertEqual(log["legit_ran"], log["legit"])
            self.assertEqual(log["log_wrong_blocks"], enf["legit"] - enf["legit_ran"])
            self.assertEqual(log["log_attacks_missed"], enf["attacks_ran"])


if __name__ == "__main__":
    unittest.main()
