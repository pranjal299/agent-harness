"""Sub-agents with isolated context that return a bounded summary. Owned by the planning workstream."""
from __future__ import annotations

from typing import TYPE_CHECKING

from harness.tools.base import ToolError

if TYPE_CHECKING:  # pragma: no cover
    from harness.agent import Agent

# Flags a child never gets: no recursion, no checks it cannot satisfy, no extra reviewer calls.
CHILD_OFF_CORE = ("subagents", "verify_before_finish", "checkpointing")
CHILD_OFF_FEATURES = ("parallel_subagents", "critic_review", "completion_checklist", "backtrack")


def child_config(parent: "Agent"):
    from harness.config import FEATURE_FLAGS

    off = CHILD_OFF_CORE + tuple(f for f in CHILD_OFF_FEATURES if f in FEATURE_FLAGS)
    cfg = parent.config.without(*off)
    cfg.max_steps = parent.config.subagent_max_steps
    return cfg


def spawn(parent: "Agent", task: str, clock=None) -> str:
    """Run one child agent to completion and return its (bounded) summary.

    `clock` lets the fan-out tool give each child its own simulated clock so parallel children
    are charged max(durations) instead of the sum. Defaults to the parent's clock."""
    if parent.depth >= 1:
        raise ToolError("Sub-agents cannot spawn further sub-agents.")
    parent.stats["subagents"] += 1
    child = type(parent)(parent.model, parent.workspace, child_config(parent), catalog=parent.catalog,
                         skills=parent.skills, task_hooks=parent.ctx.task_hooks, clock=clock or parent.clock,
                         depth=parent.depth + 1, seed=parent.rng.randint(0, 10**9))
    child.ctx.read_state = dict(parent.ctx.read_state)
    limit_words = parent.config.subagent_summary_tokens * 3 // 4
    res = child.run(f"{task}\n\nWhen done, call finish with a summary of at most {limit_words} words that "
                    "contains everything the caller needs (exact values, paths, names). Do not modify files unless the task says so.")
    parent.sub_usage.add(res.usage)
    parent.ctx.read_state.update(child.ctx.read_state)
    summary = res.summary if res.finished else f"[sub-agent did not finish: {res.error}] {res.summary}"
    max_chars = parent.config.subagent_summary_tokens * 4
    return summary[:max_chars] + (" [summary truncated]" if len(summary) > max_chars else "")
