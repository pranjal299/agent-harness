"""Orchestrator-worker fan-out: run several independent sub-agents in one call.

`spawn_subagents(tasks=[...])` runs each task in its own child agent (fresh context, bounded
summary, see subagents.py) and returns the summaries in order. Children run concurrently, so
wall-clock time is the slowest child, not the sum. Anthropic's multi-agent research system
(lead agent + parallel subagents); Claude Code runs several Task calls at once.

With a simulated clock the children run one after another for determinism, each on its own
clock, and the parent is charged the longest child time. With a real clock they run in threads.

Parameters (HarnessConfig.extra):
    parallel_subagents.max_tasks    default 8
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from harness.config import register_flag
from harness.middleware import Middleware, register
from harness.tools.base import Tool, ToolError
from harness.types import ToolSchema

from . import subagents

FANOUT = register_flag("parallel_subagents", "spawn_subagents runs several independent sub-agents concurrently",
                       area="planning")


class _ChildClock:
    """Starts at the parent's time; the parent is advanced by the slowest child afterwards."""

    def __init__(self, start: float) -> None:
        self.t = start

    def now(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.t += s

    def advance(self, s: float) -> None:
        self.t += s


def run_many(agent, tasks: list[str]) -> list[str]:
    from harness.agent import SimClock

    if isinstance(agent.clock, SimClock):
        start = agent.clock.now()
        clocks = [_ChildClock(start) for _ in tasks]
        pairs = [subagents.run_child(agent, t, clock=c) for t, c in zip(tasks, clocks)]
        agent.clock.advance(max(c.t for c in clocks) - start)
    else:
        with ThreadPoolExecutor(max_workers=len(tasks)) as ex:
            pairs = list(ex.map(lambda t: subagents.run_child(agent, t), tasks))
    subagents.record_steps(agent, [n for _, n in pairs])
    return [r for r, _ in pairs]


def spawn_subagents(ctx, args) -> str:
    agent = ctx.agent
    tasks = [str(t).strip() for t in (args.get("tasks") or []) if str(t).strip()]
    limit = int(agent.config.extra.get("parallel_subagents.max_tasks", 8))
    if not tasks:
        raise ToolError("tasks must be a non-empty list of self-contained sub-tasks.",
                        'Example: {"tasks": ["Read a.md and return its version number.", "Read b.md and return its version number."]}')
    if len(tasks) > limit:
        raise ToolError(f"At most {limit} tasks per call, got {len(tasks)}.", "Split them over several calls.")
    agent.stats["fanouts"] = agent.stats.get("fanouts", 0) + 1
    reports = run_many(agent, tasks)
    return "\n\n".join(f"## Sub-agent {i + 1}: {t[:80]}\n{r}" for i, (t, r) in enumerate(zip(tasks, reports)))


@register(FANOUT)
class ParallelSubagents(Middleware):
    def tools(self, agent):
        if not agent.config.subagents or agent.depth >= 1:
            return []
        return [Tool(ToolSchema(
            "spawn_subagents",
            "Run several independent, self-contained sub-tasks at once, each in a helper with a fresh context. "
            "Use it instead of several spawn_subagent calls when the sub-tasks do not depend on each other. "
            "Returns each helper's summary, in order.",
            {"type": "object", "properties": {"tasks": {"type": "array", "items": {"type": "string"}}},
             "required": ["tasks"]},
            examples=[{"tasks": ["Read logs/a.log and return the error count.", "Read logs/b.log and return the error count."]}]),
            spawn_subagents, read_only=True, latency_s=0.0)]
