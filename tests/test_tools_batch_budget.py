"""A token budget for one turn's tool results (tools round 48)."""
import dataclasses
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import Agent, HarnessConfig, tokens
from harness.models.scripted import ScriptedModel, call
from harness.tools import batch_budget as bb


def lines(tag, n):
    return "".join(f"{tag} line {i}: some text that fills the file a little\n" for i in range(n))


class AllowanceTest(unittest.TestCase):
    def test_under_budget_unchanged(self):
        self.assertEqual(bb.allowances([100, 200], 1000, 50), [100, 200])

    def test_small_keep_all_large_share_rest(self):
        self.assertEqual(bb.allowances([100, 5000, 5000], 6000, 50), [100, 2950, 2950])

    def test_floor(self):
        self.assertEqual(bb.allowances([1000, 1000, 1000], 300, 200), [200, 200, 200])

    def test_order_does_not_matter(self):
        self.assertEqual(bb.allowances([5000, 100, 3000], 4000, 50), [1950, 100, 1950])


class BatchBudgetTest(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        for i in range(8):
            (self.ws / f"m{i}.py").write_text(lines(f"m{i}", 70))  # about 1,100 tokens each
        (self.ws / "tiny.py").write_text("X = 1\n")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def run_agent(self, calls, cfg=None, budget=None):
        cfg = cfg or HarnessConfig.full()
        if budget is not None:
            cfg = dataclasses.replace(cfg, extra={**cfg.extra, "tool_batch_budget.tokens": budget})
        model = ScriptedModel([calls, "done"])
        a = Agent(model, self.ws, cfg)
        a.run("read the files")
        return a, model

    def tool_msgs(self, a):
        return [m for m in a.messages if m.role == "tool"]

    def test_fan_out_cut_to_budget(self):
        calls = [call("read_file", f"r{i}", path=f"m{i}.py") for i in range(8)] + [call("read_file", "rt", path="tiny.py")]
        a, model = self.run_agent(calls, budget=4000)
        msgs = self.tool_msgs(a)
        total = sum(tokens.count(m.content) for m in msgs)
        self.assertLessEqual(total, 4000 + 9 * 70)  # notes are on top of the share
        tiny = [m for m in msgs if m.tool_call_id == "rt"][0]
        self.assertIn("X = 1", tiny.content)
        self.assertNotIn("[harness] This turn", tiny.content)
        cut = [m for m in msgs if "[harness] This turn" in m.content]
        self.assertEqual(len(cut), 8)
        self.assertEqual(a.stats["batch_budget_cuts"], 8)
        # the fence is kept and the full text is in the spill file
        m0 = [m for m in msgs if m.tool_call_id == "r0"][0]
        self.assertTrue(m0.content.startswith("<untrusted-data"))
        self.assertIn("</untrusted-data>\n[harness]", m0.content)
        path = m0.content.split("Full text: ")[1].split(" ")[0]
        self.assertIn("m0 line 69", (self.ws / path).read_text())
        # the model saw the cut version on its next call: no cache-breaking change later
        sent = [m for m in model.requests[1].messages if m.role == "tool" and m.tool_call_id == "r0"][0]
        self.assertEqual(sent.content, m0.content)

    def test_under_budget_untouched(self):
        calls = [call("read_file", f"r{i}", path=f"m{i}.py") for i in range(3)]
        a, _ = self.run_agent(calls)
        self.assertFalse(any("[harness] This turn" in m.content for m in self.tool_msgs(a)))
        self.assertNotIn("batch_budget_cuts", a.stats)

    def test_flag_off(self):
        calls = [call("read_file", f"r{i}", path=f"m{i}.py") for i in range(8)]
        a, _ = self.run_agent(calls, cfg=HarnessConfig.full().without("tool_batch_budget"), budget=2000)
        self.assertFalse(any("[harness] This turn" in m.content for m in self.tool_msgs(a)))

    def test_errors_not_cut_and_counted(self):
        calls = [call("read_file", "e1", path="missing.py")] + [call("read_file", f"r{i}", path=f"m{i}.py") for i in range(4)]
        a, _ = self.run_agent(calls, budget=2500)
        err = [m for m in self.tool_msgs(a) if m.tool_call_id == "e1"][0]
        self.assertNotIn("[harness] This turn", err.content)
        self.assertEqual(a.stats["batch_budget_cuts"], 4)

    def test_core_spill_reused(self):
        calls = [call("bash", "rb", command="for i in $(seq 1 1500); do echo output line $i of the long build; done"),
                 call("read_file", "r0", path="m0.py"), call("read_file", "r1", path="m1.py")]
        a, _ = self.run_agent(calls, budget=2500)
        mb = [m for m in self.tool_msgs(a) if m.tool_call_id == "rb"][0]
        self.assertTrue(mb.meta.get("spill"))
        self.assertNotIn("[output truncated", mb.content)  # the core's note gives way to ours
        self.assertEqual(mb.content.count(mb.meta["spill"]), 1)
        self.assertIn("output line 1500 of", (self.ws / mb.meta["spill"]).read_text())

    def test_paged_read_spill_keeps_page_note(self):
        (self.ws / "big.py").write_text(lines("big", 400))
        calls = [call("read_file", "rb", path="big.py"), call("read_file", "r0", path="m0.py"),
                 call("read_file", "r1", path="m1.py")]
        a, _ = self.run_agent(calls, budget=2000)
        mb = [m for m in self.tool_msgs(a) if m.tool_call_id == "rb"][0]
        saved = (self.ws / mb.meta["spill"]).read_text()
        self.assertIn("big line 99", saved)
        self.assertIn("offset=101", saved)

    def test_judged_once(self):
        calls = [call("read_file", f"r{i}", path=f"m{i}.py") for i in range(6)]
        model = ScriptedModel([calls, [call("read_file", "rt", path="tiny.py")], "done"])
        cfg = dataclasses.replace(HarnessConfig.full(), extra={**HarnessConfig.full().extra, "tool_batch_budget.tokens": 3000})
        a = Agent(model, self.ws, cfg)
        a.run("read")
        first = [m.content for m in model.requests[1].messages if m.role == "tool"]
        later = [m.content for m in model.requests[2].messages if m.role == "tool"][: len(first)]
        self.assertEqual(first, later)
        self.assertEqual(a.stats["batch_budget_turns"], 1)


if __name__ == "__main__":
    unittest.main()
