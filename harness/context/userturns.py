"""keep_user_messages: earlier user messages survive compaction verbatim.

Compaction rebuilds the first message from the newest prompt only, so a rule the user gave in an
earlier turn ("never modify docs/") survives only if the summary, the notes or the kept tail happen to
hold it. User messages are short and authoritative, so this keeps every one of them, word for word.
"""
from __future__ import annotations

import dataclasses

from typing import TYPE_CHECKING

from harness.context.flags import KEEP_USER_MESSAGES, param
from harness.middleware import Middleware, register

if TYPE_CHECKING:
    from harness.agent import Agent


@register(KEEP_USER_MESSAGES)
class UserMessages(Middleware):
    """Records each prompt the session is run with (a follow-up turn starts a new run)."""

    def __init__(self, agent: "Agent | None" = None) -> None:
        self.prompts: list[str] = []

    def on_start(self, agent: "Agent") -> None:
        p = agent.task_prompt
        if p and (not self.prompts or self.prompts[-1] != p):
            self.prompts.append(p)

    def state(self) -> dict:
        return {"prompts": list(self.prompts)}

    def load_state(self, data: dict) -> None:
        self.prompts = list(data.get("prompts", []))


def earlier_messages(agent: "Agent") -> str:
    """The block to put in a rebuilt first message, or "" when the flag is off or there is nothing earlier."""
    if not agent.config.on(KEEP_USER_MESSAGES):
        return ""
    mw = next((m for m in getattr(agent, "middleware", []) if isinstance(m, UserMessages)), None)
    if mw is None:
        return ""
    earlier = [p for p in mw.prompts if p != agent.task_prompt]
    if not earlier:
        return ""
    budget, kept = int(param(agent.config, "user_messages_chars")), []
    for p in reversed(earlier):  # newest first; an older one that does not fit is cut to what is left
        if budget <= 0:
            break
        kept.append(p if len(p) <= budget else p[:budget] + " [...cut]")
        budget -= len(p)
    kept.reverse()
    dropped = len(earlier) - len(kept)
    lines = [f"- ... {dropped} older messages not shown"] if dropped else []
    lines += [f"{i + 1 + dropped}. {p}" for i, p in enumerate(kept)]
    agent.stats["user_messages_kept"] = agent.stats.get("user_messages_kept", 0) + len(kept)
    return ("Earlier messages from the user in this session, verbatim (they still apply unless a later "
            "message changes them):\n" + "\n".join(lines))


def opening(agent: "Agent") -> str:
    """The rebuilt first message's opening: the current task, then any earlier user messages."""
    # Without the notes block: every rebuild appends "Your notes:" (annotated by held_value_check), so the
    # opening's copy duplicated the notes at each compaction, unannotated and labelled as from earlier
    # sessions (context-round45.md).
    cfg = agent.config
    if getattr(cfg, "notes_memory", False):
        agent.config = dataclasses.replace(cfg, notes_memory=False)
        try:
            head = agent._initial_user_message(agent.task_prompt)
        finally:
            agent.config = cfg
    else:
        head = agent._initial_user_message(agent.task_prompt)
    extra = earlier_messages(agent)
    return head + "\n\n" + extra if extra else head
