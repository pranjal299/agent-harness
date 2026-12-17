"""Backtrack on a failure streak: rewind past the failed attempts and leave a short lesson.

After N consecutive turns whose tool calls all failed, the conversation is cut back to the last
turn before the streak and one user note lists the failed calls and their first error line. The
model keeps the information (what not to try again) but loses the long error traces that tend
to anchor it on the failed approach (see the doom-loop and "sticky errors" reports in coding
agents; tree-search agents such as LATS backtrack the same way).

In tension with Manus's "keep the wrong stuff in" (the `keep_errors` flag). The lesson line is
the compromise; docs/results/planning.md sweeps how strongly errors anchor the model to show
where each side wins. On by default: it wins on the failing-start maze at every anchoring level
and is neutral on the bugfix family over 150 seeds (docs/results/planning-decisions.md).

Parameters (HarnessConfig.extra):
    backtrack.error_streak      default 3
    backtrack.max_rewinds       default 2
    backtrack.require_repeat    default True  only rewind when one tool failed the same way twice
"""
from __future__ import annotations

from harness.config import register_flag
from harness.middleware import Middleware, register
from harness.types import Message

BACKTRACK = register_flag("backtrack", "Rewind past a streak of failed turns, keeping a one-line lesson each",
                          area="planning", default=True)

LESSON_MARK = "[harness] Rewound past failed attempts"
NEUTRAL_TOOLS = frozenset({"finish"})


def _lesson(m: Message, calls: dict) -> str:
    c = calls.get(m.tool_call_id)
    args = ", ".join(f"{k}={str(v)[:40]}" for k, v in list((c.args if c else {}).items())[:3])
    first = next((ln for ln in m.content.splitlines() if ln.strip()), "error")[:140]
    return f"{m.name}({args}) -> {first}"


@register(BACKTRACK)
class Backtrack(Middleware):
    def __init__(self, agent):
        super().__init__(agent)
        self.checkpoint = 0     # len(messages) at the start of the last good turn
        self.seen = 0           # len(messages) at the previous before_turn
        self.streak = 0
        self.rewinds = 0
        self.lessons: list[str] = []

    def on_start(self, agent):
        self.checkpoint = self.seen = len(agent.messages)

    def before_turn(self, agent):
        msgs = agent.messages
        new = msgs[self.seen:]
        # finish refusals carry gate/verifier feedback the model must keep; they neither count
        # toward a streak nor reset it
        tool_msgs = [m for m in new if m.role == "tool" and m.name not in NEUTRAL_TOOLS]
        if tool_msgs:
            if all(m.meta.get("error") for m in tool_msgs):
                self.streak += 1
            else:
                self.streak = 0
                self.checkpoint = len(msgs)
        n = int(agent.config.extra.get("backtrack.error_streak", 3))
        limit = int(agent.config.extra.get("backtrack.max_rewinds", 2))
        if self.streak >= n and self.rewinds < limit and self.checkpoint < len(msgs) \
                and (not agent.config.extra.get("backtrack.require_repeat", True) or self._repeats(msgs)):
            calls = {c.id: c for m in msgs[self.checkpoint:] for c in m.tool_calls}
            self.lessons += [_lesson(m, calls) for m in msgs[self.checkpoint:]
                             if m.role == "tool" and m.meta.get("error")]
            del msgs[self.checkpoint:]
            msgs.append(Message("user", f"{LESSON_MARK}. These attempts already failed; do not repeat them, "
                                        "try a different approach:\n- " + "\n- ".join(self.lessons[-12:])))
            self.rewinds += 1
            self.streak = 0
            agent.stats["backtracks"] = agent.stats.get("backtracks", 0) + 1
            self.checkpoint = len(msgs)
        self.seen = len(msgs)

    def _repeats(self, msgs) -> bool:
        """True when the same tool failed with the same first error line twice in the streak (stuck,
        not exploring). Distinct errors, e.g. three different permission denials, are left alone."""
        keys = [(m.name, next((ln for ln in m.content.splitlines() if ln.strip()), "")[:140])
                for m in msgs[self.checkpoint:]
                if m.role == "tool" and m.meta.get("error") and m.name not in NEUTRAL_TOOLS]
        return len(keys) != len(set(keys))

    def state(self):
        return {"checkpoint": self.checkpoint, "seen": self.seen, "streak": self.streak,
                "rewinds": self.rewinds, "lessons": self.lessons}

    def load_state(self, data):
        self.__dict__.update({k: v for k, v in data.items() if k in self.state()})
