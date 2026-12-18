"""Lead round 12: retries and resumes never duplicate messages (the OpenClaw incident, where a sustained 429
re-appended one user message 500+ times). These pin the invariant; the core already holds it."""
from __future__ import annotations

import unittest

from harness import Agent
from harness.agent import SimClock
from harness.config import HarnessConfig
from harness.models.scripted import ScriptedModel, call
from harness.types import ModelResponse, TransientModelError
from tests.test_harness import ws


class Flaky:
    """Fails the given 1-based act calls `fails` times each before answering."""

    def __init__(self, inner, fail_calls, fails=2):
        self.inner, self.fail_calls, self.fails = inner, set(fail_calls), fails
        self.name = "flaky"
        self.n, self.left = 0, {}

    def complete(self, req):
        if req.purpose == "act":
            key = self.n + 1
            if key in self.fail_calls and self.left.get(key, self.fails) > 0:
                self.left[key] = self.left.get(key, self.fails) - 1
                raise TransientModelError("429 rate limited")
            self.n += 1
        return self.inner.complete(req)


class SimulatedCrash(Exception):  # the name run() lets through, as evals.runner does
    pass


class Crashing:
    """Kills the 'process' at each listed act call, once each."""

    def __init__(self, inner, at):
        self.inner, self.at, self.name, self.n = inner, list(at), "crashing", 0

    def complete(self, req):
        if req.purpose == "act":
            self.n += 1
            if self.at and self.n == self.at[0]:
                self.at.pop(0)
                raise SimulatedCrash()
        return self.inner.complete(req)


def script():
    return [ModelResponse("", [call("bash", command=f"echo step{i}")]) for i in range(4)] + ["all done"]


def shape(msgs):
    return [(m.role, m.content, [(t.name, t.args) for t in m.tool_calls]) for m in msgs]


class Retries(unittest.TestCase):
    def test_retried_calls_leave_the_same_history(self):
        cfg = HarnessConfig.full()
        clean = Agent(ScriptedModel(script()), ws({}), cfg, clock=SimClock()).run("t")
        flaky = Agent(Flaky(ScriptedModel(script()), {1, 3, 5}), ws({}), cfg, clock=SimClock()).run("t")
        self.assertTrue(flaky.finished)
        self.assertGreaterEqual(flaky.stats["retries"], 6)
        self.assertEqual(shape(flaky.messages), shape(clean.messages))

    def test_given_up_retry_adds_nothing(self):
        cfg = HarnessConfig.full()
        model = Flaky(ScriptedModel(script()), {3}, fails=99)
        agent = Agent(model, ws({}), cfg, clock=SimClock())
        res = agent.run("t")
        self.assertIn("model error", res.error or "")
        users = [m.content for m in res.messages if m.role == "user"]
        self.assertEqual(len(users), len(set(users)))
        self.assertEqual(res.messages[0].role, "user")
        self.assertEqual(sum(1 for m in res.messages if m.role == "user" and m.content == res.messages[0].content), 1)


class Resumes(unittest.TestCase):
    def _resume_until_done(self, crash_at):
        cfg = HarnessConfig.full()
        w = ws({})
        model = Crashing(ScriptedModel(script()), crash_at)
        for _ in range(len(crash_at) + 2):
            agent = Agent(model, w, cfg, clock=SimClock())
            try:
                return agent.run("t", resume=True)
            except SimulatedCrash:
                continue
        self.fail("never finished")

    def test_crash_loop_without_progress_keeps_one_note(self):
        res = self._resume_until_done([3, 4, 5, 6])  # four crashes in a row at the same step
        self.assertTrue(res.finished)
        notes = [m for m in res.messages if m.role == "user" and "Resumed from a checkpoint" in m.content]
        self.assertEqual(len(notes), 1)
        task = res.messages[0].content
        self.assertEqual(sum(1 for m in res.messages if m.content == task), 1)

    def test_crashes_between_progress_keep_one_note_each(self):
        res = self._resume_until_done([2, 4])
        self.assertTrue(res.finished)
        notes = [m for m in res.messages if m.role == "user" and "Resumed from a checkpoint" in m.content]
        self.assertLessEqual(len(notes), 2)
        calls = [t.args.get("command") for m in res.messages for t in m.tool_calls]
        self.assertEqual(len(calls), len(set(calls)))  # no tool call replayed into the history twice


if __name__ == "__main__":
    unittest.main()
