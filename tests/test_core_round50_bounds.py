"""Lead round 50: every loop in the harness ends when the model never does (IAL-Scan, arXiv 2607.01641: a feedback
loop needs a bound that covers the whole path; a model-decided exit is not a bound).

Each test gives the agent a model that never finishes, with every feature flag on, and checks the run ends with the
step budget spent, a bounded number of model calls and no hang. Modes: a tool call every step, plain text every
step, `finish` refused every step by an open todo, a sub-agent every step (children never finish either), a script
that calls a tool forever, and reviewers that reject every finish."""
from __future__ import annotations

import dataclasses
import time
import unittest

from harness.agent import Agent, SimClock
from harness.config import FEATURE_FLAGS, FLAGS, HarnessConfig
from harness.models.scripted import call
from harness.types import ModelResponse, Usage
from tests.test_context_flags import _workspace

MAX_STEPS, SUB_STEPS = 12, 4


class Endless:
    """Never finishes. `act(i)` gives the i-th answer for an ordinary step; side calls (review, plan, progress,
    compact) get answers that keep the run going: reviewers reject, plans are short, summaries are short."""
    name = "endless"

    def __init__(self, act):
        self.act, self.i, self.requests = act, 0, []

    def complete(self, req):
        self.requests.append(req)
        if req.purpose == "review":
            return ModelResponse("REJECT: the work is not done yet.", usage=Usage(output_tokens=10))
        if req.purpose in ("plan", "progress", "compact"):
            return ModelResponse("1. keep going", usage=Usage(output_tokens=5))
        self.i += 1
        out = self.act(self.i)
        if isinstance(out, str):
            return ModelResponse(out, usage=Usage(output_tokens=10))
        return ModelResponse("", out if isinstance(out, list) else [out], Usage(output_tokens=30))


def _everything_on(**kw) -> HarnessConfig:
    cfg = HarnessConfig.full(context_window=20_000, checkpointing=False, env_bootstrap=False,
                             max_steps=MAX_STEPS, subagent_max_steps=SUB_STEPS,
                             features={f: True for f in FEATURE_FLAGS})
    cfg = cfg.with_(*[f for f in FLAGS if f != "checkpointing"])
    return dataclasses.replace(cfg, extra={**cfg.extra, "code_mode.timeout_s": 20, "code_mode.max_calls": 50}, **kw)


class EveryLoopEnds(unittest.TestCase):
    def _run(self, act, cfg=None, may_finish=False):
        model = Endless(act)
        a = Agent(model, _workspace(n_files=4), cfg or _everything_on(), clock=SimClock())
        t0 = time.monotonic()
        res = a.run("Tidy the files.")
        took = time.monotonic() - t0
        if not may_finish:
            self.assertFalse(res.finished)
        self.assertLessEqual(a.step, MAX_STEPS)
        self.assertLess(took, 60)
        return a, res, model

    def _bounded_calls(self, model, per_step=6):
        # main steps plus side calls (review, plan, progress, compaction) and children's steps; a loop that
        # re-asks inside a step would blow past this
        self.assertLessEqual(len(model.requests), MAX_STEPS * per_step)

    def test_tool_call_every_step(self):
        a, res, model = self._run(lambda i: call("read_file", path=f"f{i % 4}.txt"))
        self.assertEqual(a.step, MAX_STEPS)
        self._bounded_calls(model)

    def test_same_call_every_step(self):
        # loop detector nudges; the step cap still ends it
        a, res, model = self._run(lambda i: call("read_file", path="f0.txt"))
        self.assertEqual(a.step, MAX_STEPS)
        self._bounded_calls(model)

    def test_plain_text_every_step(self):
        # a text-only reply ends the run as the answer (by design); what matters is that it ends
        a, res, model = self._run(lambda i: "Still thinking about it.", may_finish=True)
        self._bounded_calls(model)

    def test_finish_refused_every_step(self):
        def act(i):
            if i == 1:
                return call("todo_write", items=[{"text": "tidy f0", "done": False}])
            return call("finish", summary="done")
        # the gates refuse a bounded number of times, then let finish through with a note; either way it ends
        a, res, model = self._run(act, may_finish=True)
        self._bounded_calls(model)

    def test_subagent_every_step(self):
        # children have no spawn tool, so their spawn calls fail and they spend their own step budget
        a, res, model = self._run(lambda i: call("spawn_subagent", task=f"tidy part {i}"))
        self.assertLessEqual(len(model.requests), MAX_STEPS * (6 + SUB_STEPS + 2))

    def test_fanout_every_step(self):
        tasks = [f"tidy part {k}" for k in range(8)]
        a, res, model = self._run(lambda i: call("spawn_subagents", tasks=tasks))
        self.assertLessEqual(len(model.requests), MAX_STEPS * (6 + 8 * (SUB_STEPS + 2)))

    def test_script_that_calls_a_tool_forever(self):
        code = "while True:\n    tools.read_file(path='f0.txt')\n"
        a, res, model = self._run(lambda i: call("run_code", code=code))
        self._bounded_calls(model)
        # each script stopped at the per-script limit, not at the timeout
        self.assertLessEqual(res.stats["tool_calls"], MAX_STEPS * (50 + 1))


class CodeModeLimit(unittest.TestCase):
    def test_stops_at_the_limit_without_making_the_next_call(self):
        from harness import codemode
        made = []

        def tool(name, args):
            made.append(name)
            return "ok"
        t0 = time.monotonic()
        out, err, n = codemode.run("while True:\n    tools.ping()\n", tool, ".", timeout=30, max_calls=25)
        self.assertLess(time.monotonic() - t0, 10)
        self.assertEqual(n, 25)
        self.assertEqual(len(made), 25)
        self.assertIn("limit of 25 tool calls", err)

    def test_no_limit_keeps_old_behaviour(self):
        from harness import codemode
        out, err, n = codemode.run("for i in range(30):\n    tools.ping()\nprint('ok')\n", lambda n, a: "x", ".",
                                   timeout=30)
        self.assertIsNone(err)
        self.assertEqual((out.strip(), n), ("ok", 30))


if __name__ == "__main__":
    unittest.main()
