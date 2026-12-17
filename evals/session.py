"""Multi-turn sessions for evals: a follow-up user message on the same agent and history.

The harness API is one run per prompt. Real sessions are not: the user gives a rule in the first
message and keeps asking for more work, and those early turns are what compaction drops (Tübingen,
arXiv 2610.31778: process and scope instructions dropped in ~36% of SWE-chat sessions).

`follow_up` keeps the whole history, appends the new user message and continues the loop. It uses
`Agent.follow_up` when the harness has one (proposal: docs/proposals/evals-followup-turns.md);
until then it goes through the resume path, which is exactly what a host app would do today. As
in the harness, compaction then pins only the newest turn's prompt (agent.task_prompt), so a rule
given in an earlier turn survives only if it stays in the kept tail, the summary or the notes.
"""
from __future__ import annotations

from harness.types import Message


def follow_up(agent, prompt: str):
    native = getattr(agent, "follow_up", None)
    if callable(native):
        return native(prompt)
    history = list(agent.messages) + [Message("user", prompt)]
    agent.ctx.finished = None

    def restore() -> bool:
        agent.messages = history
        return True

    agent._load_checkpoint = restore  # instance override, the class is untouched
    try:
        return agent.run(prompt, resume=True)
    finally:
        del agent._load_checkpoint
