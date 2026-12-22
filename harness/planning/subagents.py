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


def record_steps(parent: "Agent", child_steps: list[int]) -> None:
    """Critical-steps accounting (Kimi K2.5's metric for fan-out): a stage of children that run
    together costs the caller's latency its longest child, not the sum. `critical_sub_steps` adds
    max(steps) per stage; critical steps = orchestrator steps + critical_sub_steps."""
    if not child_steps:
        return
    parent.stats["subagent_steps"] = parent.stats.get("subagent_steps", 0) + sum(child_steps)
    parent.stats["critical_sub_steps"] = parent.stats.get("critical_sub_steps", 0) + max(child_steps)
    parent.stats["subagent_stages"] = parent.stats.get("subagent_stages", 0) + 1


def spawn(parent: "Agent", task: str, clock=None) -> str:
    """One child as its own stage (the sequential spawn_subagent tool)."""
    summary, steps = run_child(parent, task, clock)
    record_steps(parent, [steps])
    return summary


def run_child(parent: "Agent", task: str, clock=None) -> tuple[str, int]:
    """Run one child agent to completion and return its (bounded) summary.

    `clock` lets the fan-out tool give each child its own simulated clock so parallel children
    are charged max(durations) instead of the sum. Defaults to the parent's clock."""
    if parent.depth >= 1:
        raise ToolError("Sub-agents cannot spawn further sub-agents.")
    parent.stats["subagents"] += 1
    # Helper model routing (round 18): a caller can set `child_model` (e.g. a cheaper model for
    # read-only work); its usage is also kept apart in `child_model_usage` so cost can be priced.
    child_model = getattr(parent, "child_model", None)
    child = type(parent)(child_model or parent.model, parent.workspace, child_config(parent), catalog=parent.catalog,
                         skills=parent.skills, task_hooks=parent.ctx.task_hooks, clock=clock or parent.clock,
                         depth=parent.depth + 1, seed=parent.rng.randint(0, 10**9))
    child.ctx.read_state = dict(parent.ctx.read_state)
    if getattr(parent, "run_budget_ledger", None) is not None:  # round 29: helpers spend from the run's budget
        child.run_budget_ledger = parent.run_budget_ledger
        child.budget_parent = parent
    limit_words = parent.config.subagent_summary_tokens * 3 // 4
    res = child.run(f"{task}\n\nWhen done, call finish with a summary of at most {limit_words} words that "
                    "contains everything the caller needs (exact values, paths, names). Do not modify files unless the task says so.")
    parent.sub_usage.add(res.usage)
    if child_model is not None:
        from harness.types import Usage
        if getattr(parent, "child_model_usage", None) is None:
            parent.child_model_usage = Usage()
        parent.child_model_usage.add(res.usage)
    parent.ctx.read_state.update(child.ctx.read_state)
    summary = res.summary if res.finished else f"[sub-agent did not finish: {res.error}] {res.summary}"
    max_chars = parent.config.subagent_summary_tokens * 4
    return summary[:max_chars] + (" [summary truncated]" if len(summary) > max_chars else ""), res.steps
