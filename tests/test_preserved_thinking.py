"""Anthropic adapter: thinking blocks are replayed unchanged while the history before them is unchanged,
and stripped from the first edited point on (the API's own preserved-thinking rule, checked locally)."""
import tempfile
import unittest

from harness.agent import Agent, SimClock
from harness.config import HarnessConfig, recommended
from harness.models.anthropic import BINDING_BETA, AnthropicModel, render
from harness.types import Message, ModelRequest, ToolCall
from tests.test_adapters import Fake


def think_tool(n, name, inp):
    return 200, {"content": [{"type": "thinking", "thinking": "", "signature": f"sig{n}"},
                        {"type": "tool_use", "id": f"t{n}", "name": name, "input": inp}],
            "stop_reason": "tool_use", "usage": {"input_tokens": 10, "output_tokens": 5}}


def thinking_sigs(body):
    return [b["signature"] for m in body["messages"] if m["role"] == "assistant"
            for b in m["content"] if b["type"] == "thinking"]


class PreservedThinkingTest(unittest.TestCase):
    def run_agent(self, replies, cfg=None, **kw):
        fake = Fake(replies)
        self.addCleanup(fake.close)
        model = AnthropicModel("claude-opus-5-5", api_key="k", base_url=fake.url, **kw)
        cfg = cfg or recommended()  # the shipped preset keeps system prompt and tool order byte-stable
        res = Agent(model, tempfile.mkdtemp(), cfg, clock=SimClock()).run("list files twice")
        return fake, model, res

    def test_blocks_replayed_unchanged_in_an_append_only_run(self):
        fake, model, res = self.run_agent([think_tool(1, "bash", {"command": "ls"}),
                                           think_tool(2, "bash", {"command": "ls -a"}),
                                           think_tool(3, "finish", {"summary": "ok"})])
        self.assertTrue(res.finished, res.error)
        bodies = [b for _, _, b in fake.received]
        self.assertEqual(bodies[0]["thinking"], {"type": "adaptive"})
        self.assertEqual(thinking_sigs(bodies[1]), ["sig1"])
        self.assertEqual(thinking_sigs(bodies[2]), ["sig1", "sig2"])
        first = next(m for m in bodies[2]["messages"] if m["role"] == "assistant")
        self.assertEqual(first["content"][0], {"type": "thinking", "thinking": "", "signature": "sig1"})
        self.assertEqual(model.stats["thinking_turns_stripped"], 0)
        self.assertNotIn("anthropic-beta", fake.received[0][1])

    def test_naive_harness_loses_all_thinking(self):
        # minimal() mimics a naive harness: time and step in the system prompt, tool order not fixed
        fake, model, res = self.run_agent([think_tool(1, "bash", {"command": "ls"}),
                                           think_tool(2, "finish", {"summary": "ok"})], cfg=HarnessConfig.minimal())
        self.assertEqual(thinking_sigs(fake.received[1][2]), [])
        self.assertEqual(model.stats["thinking_turns_stripped"], 1)

    def _history(self, model):
        """Build a 3-turn history with stored blocks by running complete() against a fake."""
        fake = Fake([think_tool(i, "bash", {"command": f"c{i}"}) for i in (1, 2, 3)] + [think_tool(4, "finish", {})])
        self.addCleanup(fake.close)
        model.base_url = fake.url
        msgs = [Message("user", "task")]
        for i in (1, 2, 3):
            r = model.complete(ModelRequest(system="sys", messages=list(msgs), tools=[]))
            msgs.append(Message("assistant", r.text, r.tool_calls, meta={"provider_raw": r.raw}))
            msgs.append(Message("tool", f"out{i}", tool_call_id=f"t{i}", name="bash"))
        model.complete(ModelRequest(system="sys", messages=list(msgs), tools=[]))
        return fake, msgs

    def test_editing_a_tool_result_strips_that_point_on(self):
        model = AnthropicModel("claude-opus-5-5", api_key="k", base_url="http://x")
        fake, msgs = self._history(model)
        self.assertEqual(thinking_sigs(fake.received[-1][2]), ["sig1", "sig2", "sig3"])
        msgs[4] = Message("tool", "[cleared]", tool_call_id="t2", name="bash")  # clear the 2nd tool result
        head = [[{"type": "text", "text": "sys"}], []]
        out, counts = render(msgs, head)
        sigs = [b["signature"] for m in out if m["role"] == "assistant" for b in m["content"] if b["type"] == "thinking"]
        self.assertEqual(sigs, ["sig1", "sig2"])  # turn 3 came after the edit; it and later ones lose thinking
        self.assertEqual(counts, {"replayed": 2, "stripped": 1})
        tool_uses = [b["id"] for m in out if m["role"] == "assistant" for b in m["content"] if b["type"] == "tool_use"]
        self.assertEqual(tool_uses, ["t1", "t2", "t3"])  # the calls themselves stay

    def test_system_change_strips_everything(self):
        model = AnthropicModel("claude-opus-5-5", api_key="k", base_url="http://x")
        _, msgs = self._history(model)
        out, counts = render(msgs, [[{"type": "text", "text": "sys v2"}], []])
        self.assertEqual(counts, {"replayed": 0, "stripped": 3})

    def test_rewritten_turn_is_not_replayed(self):
        model = AnthropicModel("claude-opus-5-5", api_key="k", base_url="http://x")
        _, msgs = self._history(model)
        old = msgs[1]
        msgs[1] = Message("assistant", "", [ToolCall("t1", "bash", {"command": "[cleared]"})], meta=old.meta)
        out, counts = render(msgs, [[{"type": "text", "text": "sys"}], []])
        self.assertEqual(counts, {"replayed": 0, "stripped": 3})
        self.assertEqual(out[1]["content"][0]["input"], {"command": "[cleared]"})

    def test_drop_block_mode_sends_all_blocks_with_the_beta(self):
        model = AnthropicModel("claude-fable-5-2", api_key="k", base_url="http://x", binding="drop_block")
        fake, msgs = self._history(model)
        path, headers, body = fake.received[-1]
        self.assertEqual(headers["anthropic-beta"], BINDING_BETA)
        self.assertEqual(body["thinking"], {"type": "adaptive",
                                            "block_binding": {"prefix_mismatch_behavior": "drop_block"}})
        msgs[4] = Message("tool", "[cleared]", tool_call_id="t2", name="bash")
        out, _ = render(msgs, None, check=False)
        self.assertEqual(len([b for m in out for b in m["content"] if b["type"] == "thinking"]), 3)

    def test_cache_marker_does_not_count_as_an_edit(self):
        model = AnthropicModel("claude-opus-5-5", api_key="k", base_url="http://x")
        fake, _ = self._history(model)
        self.assertEqual(model.stats["thinking_turns_stripped"], 0)
        self.assertEqual(model.stats["thinking_turns_replayed"], 0 + 1 + 2 + 3)

    def test_thinking_off_and_effort(self):
        fake = Fake([think_tool(1, "finish", {"summary": "ok"})])
        self.addCleanup(fake.close)
        m = AnthropicModel("claude-haiku-4-5", api_key="k", base_url=fake.url, thinking=None, effort="low")
        m.complete(ModelRequest(system="s", messages=[Message("user", "x")], tools=[]))
        body = fake.received[0][2]
        self.assertNotIn("thinking", body)
        self.assertEqual(body["output_config"], {"effort": "low"})


if __name__ == "__main__":
    unittest.main()
