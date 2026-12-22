"""Harness configuration: every idea is a flag so it can be ablated.

`HarnessConfig.full()` turns every idea on; `HarnessConfig.minimal()` is a bare ReAct loop
(bash + file tools, full history, no guards). `RECOMMENDED` is the configuration the eval
report justifies (see docs/EVAL_REPORT.md).
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field

# Flag name -> one-line description (also the order used in reports).
# Core flags are dataclass fields below. Workstream packages add their own with register_flag();
# those live in HarnessConfig.features and behave the same in full()/minimal()/without()/with_().
FLAGS: dict[str, str] = {
    "cache_friendly": "Stable prompt prefix: no per-turn timestamps, deterministic tool order, append-only edits",
    "tool_output_cap": "Cap each tool result (tokens) with a hint to narrow the query",
    "spill_to_file": "Save full oversized outputs to a file and keep only the path + head in context",
    "clear_old_tool_results": "Replace old tool results with stubs once context passes a threshold",
    "compaction": "Summarize history near the context limit, keeping todo, notes and recent turns",
    "todo_recitation": "Todo tool, with the open plan re-stated at the end of context each turn",
    "notes_memory": "Persistent NOTES file the agent writes to and that survives compaction",
    "env_bootstrap": "Inject a workspace snapshot (tree, test command) into the first message",
    "subagents": "Delegate a sub-task to a child agent with a clean context; only its summary returns",
    "tool_search": "Defer large tool catalogs behind search_tools + call_tool",
    "code_mode": "run_code tool: model writes Python that calls tools; only printed output returns",
    "parallel_tools": "Accept several tool calls per turn and run read-only ones concurrently",
    "retry_backoff": "Retry transient model errors with exponential backoff",
    "repair_tool_args": "Repair malformed JSON tool arguments instead of failing the call",
    "edit_lint": "Reject edits that leave a Python file with a syntax error",
    "fuzzy_edit": "Apply str_replace edits despite whitespace/indent mismatches",
    "stale_edit_check": "Refuse writes to files that changed since the agent last read them",
    "keep_errors": "Keep failed calls and their errors in context (vs silently dropping them)",
    "actionable_errors": "Error messages say what went wrong and how to fix it (closest match, valid example)",
    "verify_before_finish": "Run the task's checks when the agent calls finish; refuse if they fail",
    "loop_detection": "Detect repeated action/observation or error cycles and nudge the agent",
    "budget_warnings": "Warn as the step budget runs low so the agent wraps up and verifies",
    "permissions": "Deterministic policy: confine paths to the workspace, block unlisted network, deny destructive commands",
    "injection_guard": "Label tool output as untrusted data in the system prompt and wrappers",
    "skills": "Progressive disclosure: skill names+descriptions up front, body loaded on demand",
    "checkpointing": "Write a resumable checkpoint after every step",
    "tool_examples": "Include input examples in tool schemas",
    "read_window": "read_file returns a 100-line window with line numbers by default",
}


FEATURE_FLAGS: dict[str, tuple[str, str, bool]] = {}  # name -> (description, owner area, default)


def register_flag(name: str, description: str, area: str, default: bool = True) -> str:
    """Declare a feature flag from a workstream package. Idempotent. Returns the name."""
    if name in FLAGS:
        raise ValueError(f"{name} is a core flag")
    FEATURE_FLAGS[name] = (description, area, default)
    return name


def all_flags() -> list[str]:
    return list(FLAGS) + list(FEATURE_FLAGS)


@dataclass
class HarnessConfig:
    # --- feature flags (see FLAGS) ---
    cache_friendly: bool = True
    tool_output_cap: bool = True
    spill_to_file: bool = True
    clear_old_tool_results: bool = True
    compaction: bool = True
    todo_recitation: bool = True
    notes_memory: bool = True
    env_bootstrap: bool = True
    subagents: bool = True
    tool_search: bool = True
    code_mode: bool = True
    parallel_tools: bool = True
    retry_backoff: bool = True
    repair_tool_args: bool = True
    edit_lint: bool = True
    fuzzy_edit: bool = True
    stale_edit_check: bool = True
    keep_errors: bool = True
    actionable_errors: bool = True
    verify_before_finish: bool = True
    loop_detection: bool = True
    budget_warnings: bool = True
    permissions: bool = True
    injection_guard: bool = True
    skills: bool = True
    checkpointing: bool = True
    tool_examples: bool = True
    read_window: bool = True

    # --- parameters ---
    max_steps: int = 40
    context_window: int = 200_000
    tool_output_cap_tokens: int = 2_000
    clear_trigger_tokens: int = 30_000  # start clearing old tool results above this
    clear_keep_last: int = 4
    compaction_trigger: float = 0.75  # fraction of context_window
    compaction_keep_last: int = 6
    read_window_lines: int = 100
    tool_search_threshold: int = 20  # defer catalogs bigger than this
    retry_max: int = 5
    retry_base_delay: float = 1.0
    loop_repeat_threshold: int = 3
    budget_warning_at: float = 0.75
    subagent_max_steps: int = 15
    subagent_summary_tokens: int = 600
    network_allowlist: tuple[str, ...] = ("pypi.org", "files.pythonhosted.org")
    skills_mode: str = "progressive"  # used only when skills=True; "inline" for ablation
    extra: dict = field(default_factory=dict)  # free-form parameters for workstream features
    features: dict = field(default_factory=dict)  # registered feature flag -> bool (unset = default)

    def on(self, flag: str) -> bool:
        """Is a flag on? Works for core and registered flags."""
        if flag in FLAGS:
            return getattr(self, flag)
        if flag in FEATURE_FLAGS:
            return self.features.get(flag, FEATURE_FLAGS[flag][2])
        raise KeyError(flag)

    @classmethod
    def full(cls, **overrides) -> "HarnessConfig":
        return cls(**overrides)

    @classmethod
    def minimal(cls, **overrides) -> "HarnessConfig":
        cfg = cls(**{f: False for f in FLAGS}, features={f: False for f in FEATURE_FLAGS})
        return dataclasses.replace(cfg, **overrides)

    def _set(self, flags: tuple[str, ...], value: bool) -> "HarnessConfig":
        core = {}
        feats = dict(self.features)
        for f in flags:
            if f in FLAGS:
                core[f] = value
            elif f in FEATURE_FLAGS:
                feats[f] = value
            else:
                raise KeyError(f)
        return dataclasses.replace(self, **core, features=feats)

    def without(self, *flags: str) -> "HarnessConfig":
        return self._set(flags, False)

    def with_(self, *flags: str) -> "HarnessConfig":
        return self._set(flags, True)

    def enabled(self) -> list[str]:
        return [f for f in all_flags() if self.on(f)]


def recommended() -> HarnessConfig:
    """Filled in from the eval report; see docs/EVAL_REPORT.md for the evidence."""
    from .recommended import RECOMMENDED_OFF, RECOMMENDED_ON, RECOMMENDED_SETTINGS

    cfg = HarnessConfig.full().with_(*RECOMMENDED_ON).without(*RECOMMENDED_OFF)
    names = {f.name for f in dataclasses.fields(HarnessConfig)}
    fields = {k: v for k, v in RECOMMENDED_SETTINGS.items() if k in names}  # plain config fields (lead round 36)
    extra = {k: v for k, v in RECOMMENDED_SETTINGS.items() if k not in names}
    return dataclasses.replace(cfg, **fields, extra={**cfg.extra, **extra})
