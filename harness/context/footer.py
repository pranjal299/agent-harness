"""Status footer (Freehand, arXiv 2612.02442): a numbers-only line telling the model where it stands.

The line is a tail note, so it is appended to the newest tool result of the turn before that result is first
sent and is never edited afterwards. That keeps it append-only: it breaks neither the prompt cache nor
preserved thinking, unlike a footer kept in the system prompt or rewritten every turn.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from harness.context.flags import STATUS_FOOTER
from harness.middleware import Middleware, register

if TYPE_CHECKING:  # pragma: no cover
    from harness.agent import Agent


def footer_line(agent: "Agent") -> str:
    cfg = agent.config
    n = agent.context_tokens()
    pct = round(100 * n / cfg.context_window) if cfg.context_window else 0
    return (f"[status] turn {agent.step} of {cfg.max_steps} | context {n / 1000:.1f}k of "
            f"{cfg.context_window / 1000:.0f}k tokens ({pct}%) | cost so far ${agent.usage.cost():.2f}")


@register(STATUS_FOOTER)
class StatusFooter(Middleware):
    def tail_notes(self, agent: "Agent") -> list[str]:
        agent.stats["footers"] = agent.stats.get("footers", 0) + 1
        return [footer_line(agent)]
