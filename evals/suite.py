"""Task families and named configs used by the ablation suite."""
from __future__ import annotations

from harness.config import HarnessConfig
from evals.tasks.benchreport import BenchReportBoilerplateTask, BenchReportTask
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
    "benchreport": BenchReportTask,              # ws/context: unrepeatable result + long reading (eviction, archive_cleared)
    "benchreport_bp": BenchReportBoilerplateTask,  # ws/context: same with shared headers (evict_common_min)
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


def _value(v: str):
    low = v.lower()
    if low in ("true", "on", "yes"):
        return True
    if low in ("false", "off", "no"):
        return False
    for conv in (int, float):
        try:
            return conv(v)
        except ValueError:
            pass
    return v


def config_by_name(name: str) -> HarnessConfig:
    """'full', 'minimal', '-flag', '+flag'; several flags or groups: '-@context', '-compaction,notes_memory',
    '+@recovery'. Modifiers after '|' apply in order to the config before them: '+flag' / '-flag' turn a flag
    on or off ('recommended' is also a base), 'field=value' sets a HarnessConfig field, 'area.param=value' sets cfg.extra. Example:
    'full|+episode_eviction|context.evict_requires_use=false|clear_trigger_tokens=50000'."""
    if "|" in name:
        import dataclasses
        base, *mods = name.split("|")
        cfg = config_by_name(base)
        fields = {f.name for f in dataclasses.fields(cfg)}
        for mod in (m.strip() for m in mods):
            if mod.startswith("+"):
                cfg = cfg.with_(*_flags(mod[1:]))
            elif mod.startswith("-"):
                cfg = cfg.without(*_flags(mod[1:]))
            elif "=" in mod:
                key, val = (x.strip() for x in mod.split("=", 1))
                if key in fields:
                    cfg = dataclasses.replace(cfg, **{key: _value(val)})
                elif "." in key:
                    cfg = dataclasses.replace(cfg, extra={**cfg.extra, key: _value(val)})
                else:
                    raise KeyError(f"{name}: unknown config field {key!r}")
            elif mod:
                raise KeyError(f"{name}: cannot read modifier {mod!r}")
        return cfg
    if "~" in name:  # A/A alias: same config under another name, to measure run-to-run noise
        return config_by_name(name.split("~", 1)[0])
    if name == "full":
        return HarnessConfig.full()
    if name == "minimal":
        return HarnessConfig.minimal()
    if name == "recommended":
        from harness.config import recommended
        return recommended()
    if name.startswith("-"):
        return HarnessConfig.full().without(*_flags(name[1:]))
    if name.startswith("+"):
        return HarnessConfig.minimal().with_(*_flags(name[1:]))
    raise KeyError(name)
