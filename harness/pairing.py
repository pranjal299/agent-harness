"""Every tool call in the history has exactly one result (lead round 27).

vHarness (arXiv 2612.20556) found stateful bugs in agent harnesses where a cancelled or crashed tool call left
a call with no result in the history, or a result arrived for a call the history no longer held. Providers
reject such a request outright (a tool_use without its tool_result), so the session cannot go on.

`repair(messages)` returns the history with each missing result filled by a short marker placed right after
the calls of its turn, and each result whose call is not in the history turned into a plain note. A sound
history comes back unchanged (the same list), so the cached prefix is untouched in the normal case.
"""
from __future__ import annotations

from .types import Message

CANCELLED = ("Error: interrupted before this call returned a result. It may or may not have run; "
             "check its effect before calling it again.")
LATE = "[harness] A result arrived for a call that is no longer pending ({name}); it was kept as a note:\n"


def marker(call) -> Message:
    return Message("tool", CANCELLED, tool_call_id=call.id, name=call.name,
                   meta={"args": call.args, "error": True, "cancelled": True})


def repair(messages: list[Message]) -> tuple[list[Message], int, int]:
    """(history, results filled in, orphan results turned into notes)."""
    out: list[Message] = []
    filled = orphans = 0
    pending: list = []  # calls of the newest assistant turn still waiting for a result

    def flush() -> None:
        nonlocal filled
        for c in pending:
            out.append(marker(c))
            filled += 1
        pending.clear()

    for m in messages:
        if m.role == "tool":
            hit = next((c for c in pending if c.id == m.tool_call_id), None)
            if hit is not None:
                pending.remove(hit)
                out.append(m)
            else:
                orphans += 1
                out.append(Message("user", LATE.format(name=m.name or "unknown tool") + (m.content or "")))
            continue
        flush()  # results belong right after their turn's calls; anything else first closes the turn
        out.append(m)
        if m.role == "assistant" and m.tool_calls:
            pending = list(m.tool_calls)
    flush()
    if not filled and not orphans:
        return messages, 0, 0
    return out, filled, orphans
