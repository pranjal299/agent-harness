"""Flags left off in the recommended preset (full minus these). Lead's decision, Dec 17 round 2.

Evidence: docs/EVAL_REPORT.md (16,170 simulated episodes, 11 task types, leave-one-out from full)
plus the workstream write-ups in docs/proposals/. Every number comes from the simulated model
(evals/simmodel.py), not a real model.

Off, with the reason:
- compaction_rehydrate: ws/context round 1, success fell (30% to 10% on its task).
- critic_review, completion_checklist: ws/planning, no gain and extra cost.
- stop_when_stuck: ws/planning round 2, 10 to 45% cheaper but loses late recoveries.
- code_mode, code_chaining_hint: adds cost with no gain in the suite; ws/tools round 5 found the
  weakest model loses runs to script bugs. Worth turning on for strong models.
- tool_search_direct: ws/tools round 1, about 30% more cost with no success gain.
- memory_folder: helps only across sessions (evals/context_memory.py) and writes outside the
  workspace, so it is opt-in.

Left on without a significant result in the suite, because the suite cannot measure their
purpose yet: checkpointing (crash resume), injection_guard (the simulated model ignores the
label), mcp_sanitize, mcp_description_lint, tool_error_classes (observation only),
episode_eviction and archive_cleared (gains on ws/context's own tasks, no harm in the suite),
concise_default and result_shaping (gains on ws/tools' own tasks, no harm in the suite),
parallel_subagents (wall-clock, not success).
"""
RECOMMENDED_OFF: tuple[str, ...] = (
    "code_chaining_hint",
    "code_mode",
    "compaction_rehydrate",
    "completion_checklist",
    "critic_review",
    "memory_folder",
    "stop_when_stuck",
    "tool_search_direct",
)
