"""Sub-agents with isolated context that return a bounded summary. Owned by the planning workstream."""
from __future__ import annotations

from typing import TYPE_CHECKING

from harness.tools.base import ToolError

if TYPE_CHECKING:  # pragma: no cover
    from harness.agent import Agent


def spawn(parent: "Agent", task: str) -> str:
    if parent.depth >= 1:
        raise ToolError("Sub-agents cannot spawn further sub-agents.")
    parent.stats["subagents"] += 1
    cfg = parent.config.without("subagents", "verify_before_finish", "checkpointing")
    cfg.max_steps = parent.config.subagent_max_steps
    child = type(parent)(parent.model, parent.workspace, cfg, catalog=parent.catalog, skills=parent.skills,
                  task_hooks=parent.ctx.task_hooks, clock=parent.clock, depth=parent.depth + 1,
                  seed=parent.rng.randint(0, 10**9))
    child.ctx.read_state = dict(parent.ctx.read_state)
    limit_words = parent.config.subagent_summary_tokens * 3 // 4
    res = child.run(f"{task}\n\nWhen done, call finish with a summary of at most {limit_words} words that "
                    "contains everything the caller needs (exact values, paths, names). Do not modify files unless the task says so.")
    parent.sub_usage.add(res.usage)
    parent.ctx.read_state.update(child.ctx.read_state)
    summary = res.summary if res.finished else f"[sub-agent did not finish: {res.error}] {res.summary}"
    max_chars = parent.config.subagent_summary_tokens * 4
    return summary[:max_chars] + (" [summary truncated]" if len(summary) > max_chars else "")
