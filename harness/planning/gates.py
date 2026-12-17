"""Completion gates: refuse a "done" claim until the plan and the task say it is done.

* todo_gate: refuse `finish` while the todo list still has open items (the model either does
  them or removes them on purpose). Cheap, objective, needs no verifier.
* completion_checklist: the first time the agent claims completion, ask it once to re-read the
  original request and check each requirement against evidence (LangChain Deep Agents'
  pre-completion checklist; Anthropic's "verify before you finish" guidance). Skipped by
  default when the task has an executable verifier and verify_before_finish is on, because the
  verifier already gives a stronger, objective check.

Parameters (HarnessConfig.extra):
    todo_gate.reset_on_progress     default True  a successful tool call since the last refusal starts a fresh count
    todo_gate.max_refusals          default 4   consecutive refusals with no progress in between,
                                                then let it finish (no deadlock on an impossible item)
    completion_checklist.with_verifier  default False
"""
from __future__ import annotations

from harness.config import register_flag
from harness.middleware import Middleware, register
from harness.tools.meta import render_todos

TODO_GATE = register_flag("todo_gate", "Refuse finish while todo items are still open", area="planning")
CHECKLIST = register_flag("completion_checklist",
                          "On the first completion claim, ask once for a requirement-by-requirement check",
                          area="planning", default=False)

CHECKLIST_MARK = "[harness] Pre-completion check"


@register(TODO_GATE)
class TodoGate(Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        self.refusals = 0          # consecutive refusals with no successful tool call in between
        self.progress_mark = -1

    def on_finish(self, agent, summary):
        open_items = [t for t in agent.ctx.todos if t["status"] != "done"]
        limit = int(agent.config.extra.get("todo_gate.max_refusals", 4))
        progress = agent.stats["tool_calls"] - agent.stats["tool_errors"]
        reset = agent.config.extra.get("todo_gate.reset_on_progress", True)
        if reset and progress != self.progress_mark:
            self.refusals = 0  # work happened since the last refusal: this is a new claim
        if not open_items or self.refusals >= limit:
            return None
        self.refusals += 1
        self.progress_mark = progress
        agent.stats["todo_gate_refusals"] = agent.stats.get("todo_gate_refusals", 0) + 1
        return (False, "[harness] Your todo list still has open items:\n" + render_todos(open_items) +
                "\nDo them, or update the list with todo_write if they no longer apply, then call finish again.")

    def state(self):
        return {"refusals": self.refusals, "progress_mark": self.progress_mark}

    def load_state(self, data):
        self.refusals = data.get("refusals", 0)
        self.progress_mark = data.get("progress_mark", -1)


@register(CHECKLIST)
class CompletionChecklist(Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        self.asked = False

    def on_finish(self, agent, summary):
        if self.asked:
            return None
        has_verifier = agent.verifier is not None and agent.config.verify_before_finish
        if has_verifier and not agent.config.extra.get("completion_checklist.with_verifier", False):
            return None
        self.asked = True
        agent.stats["checklist_asks"] = agent.stats.get("checklist_asks", 0) + 1
        return (False, f"{CHECKLIST_MARK}: before finishing, re-read the original request at the top of the "
                "conversation. List every requirement in it and, for each one, point to the evidence that it is "
                "met (a file you read back, a command output). Do anything that is missing, then call finish again.")

    def state(self):
        return {"asked": self.asked}

    def load_state(self, data):
        self.asked = data.get("asked", False)
