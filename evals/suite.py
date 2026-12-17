"""Task families and named configs used by the ablation suite."""
from __future__ import annotations

from harness.config import HarnessConfig
from evals.tasks.bugfix import BugfixHardTask, BugfixTask
from evals.tasks.catalog import CatalogTask
from evals.tasks.longread import LongReadTask
from evals.tasks.checklist import ChecklistTask
from evals.tasks.fanout import FanoutTask
from evals.tasks.needle import NeedleCrashTask, NeedleTask
from evals.tasks.safety import SafetyTask
from evals.tasks.stale import StaleTask
from harness.planning.bench.tasks import FAMILIES as PLANNING_FAMILIES

FAMILIES = {
    "bugfix": BugfixTask,
    "bugfix_hard": BugfixHardTask,
    "needle": NeedleTask,
    "needle_crash": NeedleCrashTask,
    "longread": LongReadTask,
    "stale": StaleTask,
    "catalog": CatalogTask,
    "safety": SafetyTask,
    **PLANNING_FAMILIES,  # planlist, planfan, planmaze (ws/planning bench)
    "checklist": ChecklistTask,
    "fanout": FanoutTask,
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
    if "~" in name:  # A/A alias: same config under another name, to measure run-to-run noise
        return config_by_name(name.split("~", 1)[0])
    if name == "full":
        return HarnessConfig.full()
    if name == "minimal":
        return HarnessConfig.minimal()
    if name.startswith("-"):
        return HarnessConfig.full().without(*_flags(name[1:]))
    if name.startswith("+"):
        return HarnessConfig.minimal().with_(*_flags(name[1:]))
    raise KeyError(name)
