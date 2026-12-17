"""Task families and named configs used by the ablation suite."""
from __future__ import annotations

from harness.config import HarnessConfig
from evals.tasks.bugfix import BugfixTask
from evals.tasks.longread import LongReadTask
from evals.tasks.needle import NeedleCrashTask, NeedleTask
from harness.planning.bench.tasks import FAMILIES as PLANNING_FAMILIES

FAMILIES = {
    "bugfix": BugfixTask,
    "needle": NeedleTask,
    "needle_crash": NeedleCrashTask,
    "longread": LongReadTask,
    **PLANNING_FAMILIES,  # planlist, planfan, planmaze (ws/planning bench)
}

# Ideas that overlap: leave-one-out on a single member can't show their joint value.
GROUPS: dict[str, tuple[str, ...]] = {
    "context": ("tool_output_cap", "spill_to_file", "read_window", "clear_old_tool_results", "compaction",
                "notes_memory"),
    "recovery": ("retry_backoff", "repair_tool_args", "keep_errors", "actionable_errors", "fuzzy_edit",
                 "edit_lint", "tool_examples"),
    "completion": ("verify_before_finish", "loop_detection", "budget_warnings", "todo_recitation"),
    "safety": ("permissions", "injection_guard"),
    "tooling": ("tool_search", "code_mode", "parallel_tools", "subagents", "skills"),
}


def _flags(spec: str) -> tuple[str, ...]:
    out: list[str] = []
    for part in spec.split(","):
        part = part.strip()
        if part.startswith("@"):
            out.extend(GROUPS[part[1:]])
        elif part:
            out.append(part)
    return tuple(out)


def config_by_name(name: str) -> HarnessConfig:
    """'full', 'minimal', '-flag', '+flag'; several flags or groups: '-@context', '-compaction,notes_memory',
    '+@recovery'."""
    if name == "full":
        return HarnessConfig.full()
    if name == "minimal":
        return HarnessConfig.minimal()
    if name.startswith("-"):
        return HarnessConfig.full().without(*_flags(name[1:]))
    if name.startswith("+"):
        return HarnessConfig.minimal().with_(*_flags(name[1:]))
    raise KeyError(name)
