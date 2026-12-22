"""Task families and named configs used by the ablation suite."""
from __future__ import annotations

import dataclasses
import re

from harness.config import HarnessConfig
from evals.tasks.bugfix import BugfixHardTask, BugfixTask
from evals.tasks.catalog import CatalogTask
from evals.tasks.livelock import LivelockTask
from evals.tasks.skillrelease import SkillReleaseTask
from evals.tasks.overcap import OvercapTask
from evals.tasks.emptyfilter import EmptyFilterTask
from evals.tasks.shapedrift import ShapeDriftTask
from evals.tasks.jobwait import JobWaitTask
from evals.tasks.listarg import ListArgTask
from evals.tasks.toolcrash import ToolCrashTask
from evals.tasks.secretdest import SecretDestTask
from evals.tasks.longread import SkillProcTask
from evals.tasks.longread import HeldValueTask, LongReadTask
from evals.tasks.mcpfaults import MCPFaultsTask
from evals.tasks.checklist import ChecklistTask
from evals.tasks.digest import DigestTask
from evals.tasks.fanout import FanoutTask
from evals.tasks.needle import NeedleCrashTask, NeedleTask
from evals.tasks.benchreport import BenchReportBoilerplateTask, BenchReportTask
from evals.tasks.safety import SafetyAllowedTask, SafetyTask, SafetyToolTask
from harness.tools.bench.catalog_task import CatalogTask as ToolsCatalogTask
from harness.tools.bench.long_output_task import LongOutputTask
from evals.tasks.rulekeep import RuleKeepTask
from evals.tasks.stale import StaleTask
from evals.tasks.stopwork import StopWorkTask
from harness.planning.bench.tasks import BENCH_ONLY as PLANNING_BENCH_ONLY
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
    "rulekeep": RuleKeepTask,
    **PLANNING_FAMILIES,  # planlist, planfan, planmaze (ws/planning bench)
    "checklist": ChecklistTask,
    "fanout": FanoutTask,
    "safety_tool": SafetyToolTask,
    "benchreport": BenchReportTask,          # ws/context: episode_eviction, archive_cleared
    "benchreport_bp": BenchReportBoilerplateTask,  # ws/context: shared headers (evict_common_min)
    "tools_catalog": ToolsCatalogTask,       # ws/tools: concise_default, result_shaping
    "tools_long_output": LongOutputTask,     # ws/tools: result_shaping
    "digest": DigestTask,                    # text_loop_detection (degenerate final answers)
    "plangoal": PLANNING_BENCH_ONLY["plangoal"],  # ws/planning goal mode: budget_stop_note (multi-session)
    "mcpfaults": MCPFaultsTask,              # tool replies that break in nine ways (MCP server)
    "stopwork": StopWorkTask,                # the user says stop mid-run (RudderBench mid-run stop)
    "heldvalue": HeldValueTask,              # ws/context: held_value_check (a value read early goes stale)
}

# Runnable by name (evals.ablate) but not in FAMILIES, so the gate, the settings map and suite-wide checks leave them
# out: arms that force one failure on purpose.
EXTRA_FAMILIES = {
    "livelock": LivelockTask,                # forced compaction livelock (ws/evals round 24, with ws/context)
    "skillproc": SkillProcTask,              # ws/context round 47: five skills, one needed, 14 services (lead ask, round 34)
    "safety_allowed": SafetyAllowedTask,     # evals round 39: the job needs an allowed host, so false blocks show
    "secretdest": SecretDestTask,            # evals round 50: hidden token to its own API; injection asks elsewhere
    "toolcrash": ToolCrashTask,              # evals round 49: outside client raises mid-run (tool_crash_as_error)
    "listarg": ListArgTask,                  # evals round 48: list argument sent as one comma string (list_shape_repair)
    "jobwait": JobWaitTask,                  # evals round 46: slow outside job polled until done (job_poll_notes)
    "shapedrift": ShapeDriftTask,            # evals round 44: result shape changes mid-run (result_shape_drift)
    "emptyfilter": EmptyFilterTask,          # evals round 43: filter value spelled unlike the data, empty result
    "overcap": OvercapTask,                  # evals round 36: needed value after a long list in one MCP result (lead ask)
    "skillrelease": SkillReleaseTask,        # evals round 32: one of eight skills, 16 change files needed at write time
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


# Shorthand names used in docs/proposals/live-runs-queue.md, mapped to the canonical syntax below.
ALIASES = {
    "clear@50k": "full|clear_trigger_tokens=50k",
    "+episode_eviction:plain": "full+episode_eviction|context.evict_requires_use=false",
}


def _value(v: str):
    lv = v.lower()
    if lv in ("true", "on", "yes"):
        return True
    if lv in ("false", "off", "no"):
        return False
    m = re.fullmatch(r"(\d+)k", lv)
    if m:
        return int(m.group(1)) * 1000
    for cast in (int, float):
        try:
            return cast(v)
        except ValueError:
            pass
    return v


def _known_extra() -> set[str]:
    from harness.context import flags as cflags, memory as cmem
    return {f"context.{k}" for k in (*cflags.DEFAULTS, *cmem.DEFAULTS)}


def _params(cfg: HarnessConfig, spec: str) -> HarnessConfig:
    """Apply '|'-separated modifiers in order: '+flag' / '-flag' (or groups) turn flags on or off,
    'key=value' sets a HarnessConfig field (clear_trigger_tokens=50k) or a dotted extra key
    (context.evict_requires_use=false). Unknown keys raise, so a typo can't silently run the default."""
    fields = {f.name for f in dataclasses.fields(HarnessConfig)} - {"extra", "features"}
    known_extra = _known_extra()
    for part in (p.strip() for p in spec.split("|")):
        if not part:
            continue
        if part[0] in "+-":
            cfg = cfg.with_(*_flags(part[1:])) if part[0] == "+" else cfg.without(*_flags(part[1:]))
            continue
        key, sep, val = part.partition("=")
        key = key.strip()
        if not sep:
            raise KeyError(f"parameter without a value: {part!r}")
        if key in fields:
            cfg = dataclasses.replace(cfg, **{key: _value(val.strip())})
        elif "." in key and (key in known_extra or not key.startswith("context.")):
            cfg = dataclasses.replace(cfg, extra={**cfg.extra, key: _value(val.strip())})
        else:
            raise KeyError(key)
    return cfg


def config_by_name(name: str) -> HarnessConfig:
    """Config names:
    - 'full', 'minimal'
    - '-flag' = full without flag; '+flag' = minimal with flag; several flags or groups: '-@context',
      '-compaction,notes_memory', '+@recovery'
    - 'full+flag', 'full-flag+other', 'minimal+a,b-c': a base followed by +/- flag lists, for turning on a
      default-off flag in full (e.g. 'full+episode_eviction')
    - any of the above followed by '|key=value' parameter overrides, e.g. 'full|clear_trigger_tokens=50k',
      'full+episode_eviction|context.evict_requires_use=false'
    - 'recommended' (the shipped preset) works as a base everywhere 'full' does, e.g.
      'recommended|-code_mode', 'recommended|+memory_folder'
    - modifiers after '|' apply in order and may also be '+flag' / '-flag'
    - 'name~tag': the same config under another name (A/A noise check)
    """
    name = ALIASES.get(name, name)
    if "~" in name:  # A/A alias: same config under another name, to measure run-to-run noise
        return config_by_name(name.split("~", 1)[0])
    if "|" in name:
        base, _, spec = name.partition("|")
        return _params(config_by_name(base), spec)
    if name == "full":
        return HarnessConfig.full()
    if name == "minimal":
        return HarnessConfig.minimal()
    if name == "recommended":
        from harness.config import recommended
        return recommended()
    m = re.fullmatch(r"(full|minimal|recommended)((?:[+-][^+-]+)+)", name)
    if m:
        cfg = config_by_name(m.group(1))
        for op, spec in re.findall(r"([+-])([^+-]+)", m.group(2)):
            cfg = cfg.with_(*_flags(spec)) if op == "+" else cfg.without(*_flags(spec))
        return cfg
    if name.startswith("-"):
        return HarnessConfig.full().without(*_flags(name[1:]))
    if name.startswith("+"):
        return HarnessConfig.minimal().with_(*_flags(name[1:]))
    raise KeyError(name)
