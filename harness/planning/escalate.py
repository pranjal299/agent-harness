"""Step up the model after a failed check (round 24, the lead's pick).

Idea (ideas log, Dec 21; Factory's index, 61 tasks x 3): run at low effort first and retry at high
effort only when the tests fail, so the costly setting is paid for only on the tasks that need it.
Here the step is a model change: the caller sets `agent.escalation_model` (as it sets
`child_model` for helpers), and once the task's own check has refused a finish
`verify_escalation.after` times (default 1), the run continues on that model, in the same context.
Only the task verifier's refusals count, not a planning gate's ([harness] refusals), and only on the
top-level run. The cache is reset at the switch, since another model shares no cached prefix, and
the usage up to the switch is kept in `agent.escalation_usage_before` so it can be priced apart.

Parameters (HarnessConfig.extra):
    verify_escalation.after   failed checks before the switch (default 1)
"""
from __future__ import annotations

from harness.config import register_flag
from harness.middleware import Middleware, register
from harness.types import Usage

VERIFY_ESCALATION = register_flag("verify_escalation",
                                  "After a failed task check, continue on the caller's escalation model",
                                  area="planning", default=False)
FAILED = "verification failed."


def _copy(u: Usage) -> Usage:
    c = Usage()
    c.add(u)
    return c


@register(VERIFY_ESCALATION)
class VerifyEscalation(Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        self.fails = 0
        self.done = False
        self.seen = 0  # messages already looked at (text-only completions)

    def _failed_check(self, agent, text: str) -> None:
        if self.done or agent.depth >= 1 or FAILED not in text:
            return
        report = text.split(FAILED, 1)[1].lstrip()
        if report.startswith("[harness]"):
            return  # a planning gate's refusal, not the task's own check
        self.fails += 1
        target = getattr(agent, "escalation_model", None)
        if target is None or self.fails < int(agent.config.extra.get("verify_escalation.after", 1)):
            return
        agent.escalation_usage_before = _copy(agent.usage)
        agent.model = target
        agent.cache.reset()
        self.done = True
        agent.stats["verify_escalations"] = 1
        agent.stats["escalated_at_step"] = agent.step

    def after_tool(self, agent, call, out, is_error):
        if is_error and call.name == "finish":
            self._failed_check(agent, out or "")
        return None

    def before_turn(self, agent) -> None:
        # a reply without tool calls is a claim of completion; a failed check comes back as a user note
        new = agent.messages[self.seen:]
        self.seen = len(agent.messages)
        for m in new:
            if m.role == "user" and m.content.startswith("[harness] Not finished: " + FAILED):
                self._failed_check(agent, m.content)

    def state(self):
        return {"fails": self.fails, "done": self.done}

    def load_state(self, data):
        self.fails = data.get("fails", 0)
        self.done = data.get("done", False)
