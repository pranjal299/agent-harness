"""Feature flags owned by the context workstream. Each is ablated by the eval suite."""
from __future__ import annotations

from harness.config import register_flag

CLEAR_BEFORE_COMPACT = register_flag(
    "clear_before_compact",
    "Near the context limit, clear old tool results first and summarize only if still over",
    area="context")
COMPACTION_REHYDRATE = register_flag(
    "compaction_rehydrate",
    "After compaction, re-attach the most recently read file windows (fresh from disk)",
    area="context", default=False)  # off: on longread it cut weak success 30% -> 10% (docs/proposals/context-round1.md)

EPISODE_EVICTION = register_flag(
    "episode_eviction",
    "Clear exploration results (reads, greps, listings) once a later action has used them; keep action results",
    area="context", default=False)

ARCHIVE_CLEARED = register_flag(
    "archive_cleared",
    "When clearing or evicting output of a tool that cannot simply be re-run (bash, catalog calls, code), "
    "save it to .harness/archive and point to the file",
    area="context", default=False)

BATCHED_CLEARING = register_flag(
    "batched_clearing",
    "Clear or evict only when that frees at least a set number of tokens, so the prompt cache "
    "is broken less often (Anthropic's clear_at_least)",
    area="context", default=False)

COST_AWARE_CLEARING = register_flag(
    "cost_aware_clearing",
    "Clear or evict old results only when it pays: the tokens freed, read again on each of the turns likely left, "
    "must outweigh rewriting the cached history after the first cleared result (batched_clearing with a "
    "threshold that scales with how much history the clear would break and how long the task has left)",
    area="context", default=False)
STATUS_FOOTER = register_flag(
    "status_footer",
    "Append a numbers-only status line (turn, context used, cost so far) to the newest tool result each turn; "
    "append-only, so the cache and preserved thinking are untouched (Freehand)",
    area="context", default=False)  # off: the simulator cannot value it; live-run arm (context-round17.md)
READ_LEDGER = register_flag(
    "compaction_read_ledger",
    "After compaction, list every file read this session (carried across compactions), not only the last five, "
    "so the model does not re-read files whose facts the summary or notes already hold",
    area="context", default=False)

RULE_COMPACTION = register_flag(
    "rule_compaction",
    "Compact by rule with no model call: older tool outputs and assistant text are cut to their first lines, "
    "long call arguments are cut, the task, notes, todos and recent turns stay, and the oldest turns are dropped "
    "(listed as an exact action log) only if still too large (CliffCompaction, arXiv 2609.26779)",
    area="context", default=False)

KEEP_USER_MESSAGES = register_flag(
    "keep_user_messages",
    "Carry every earlier user message of the session verbatim through compaction (summary, rule, reset and "
    "observe), not only the newest prompt, so rules given in an earlier turn survive (Qwen Code; constraint "
    "survival, arXiv 2610.31778)",
    area="context", default=False)

RULE_GUARD = register_flag(
    "rule_guard",
    "Restate a user's rule right before a step that would break it: a write, edit or delete of a path that a "
    "\"never\" or \"do not\" sentence in a user message names is held once, with that sentence quoted, and runs "
    "if the model makes the same call again (Hanyang rule placement: restated before the step 1.7% violations "
    "vs 49.4% after one compaction)",
    area="context", default=False)
SUMMARY_PROVENANCE = register_flag(
    "summary_provenance",
    "In compaction, mark where each part of the transcript came from (only the user's own messages are labelled "
    "user; tool output is fenced as data; an earlier summary is labelled model-written) and fence the new summary "
    "as model-written, so text from a tool result cannot come back as something the user said",
    area="context", default=False)
CACHED_COMPACTION = register_flag(
    "cached_compaction",
    "Ask for the compaction summary as one more message on the agent's own request (same tools, system prompt "
    "and history), so the summary call reads the cached prefix instead of writing the whole history again "
    "(Claude Code and Codex fork compaction from the parent's exact prefix)",
    area="context", default=False)
HELD_VALUE_CHECK = register_flag(
    "held_value_check",
    "Link each note to the file its values came from; when that file changes and the agent has not read it since, "
    "say so once at the end of the context and mark the note wherever notes are shown again (stale held state, "
    "arXiv 2612.11030)",
    area="context", default=False)
OBSERVATIONAL_MEMORY = register_flag(
    "observational_memory",
    "Observe early: once the turns before the recent tail pass a share of the compaction trigger, a model call "
    "turns them into dated priority notes kept in the first message; a second call merges the notes when they "
    "grow. A forced compaction observes too (Mastra observational memory)",
    area="context", default=False)

ANCHORED_COMPACTION = register_flag(
    "anchored_compaction",
    "On the second and later compactions, keep the earlier summary word for word and summarize only the span "
    "cut since then, then append (Factory's anchored summaries); falls back to a full summary when the "
    "anchor grows past a cap",
    area="context", default=False)
REPO_MAP = register_flag(
    "repo_map",
    "Give the model a map of where things are defined: a token-capped symbol map in the first message, and, "
    "after each tool result, the definition sites of known symbols that result names (Aider-style ranking "
    "by mention). Both are append-only",
    area="context", default=False)
CONTEXT_RESET = register_flag(
    "context_reset",
    "When compaction triggers, drop the history without asking the model for a summary: keep the task, "
    "notes, todos, a mechanical log of the actions taken and the recent tail (discard-all, Kimi K2.5)",
    area="context", default=False)

SKILL_TRACE = register_flag(
    "skill_trace",
    "Record the skill lifecycle in run stats: skills available, load requests (and unknown names), skills loaded, "
    "reloads, and loaded skill bodies later cleared or evicted. Observability only (Langfuse skill tracing)",
    area="context", default=True)

# Parameters live in HarnessConfig.extra["context.<name>"]; defaults here.
DEFAULTS = {
    "rehydrate_files": 3,
    "rehydrate_tokens": 6_000,
    "episode_trigger_tokens": 8_000,  # was 16k; 8k = 4k with batched_clearing on, cheaper suite-wide (context-round13.md)
    "clear_at_least": 4_000,  # batched_clearing: skip a clearing/eviction that frees less than this  # 8k saves more but cost weak longread -10 [-22,0] (context-round3.md)
    "anchor_max_tokens": 6_000,  # anchored_compaction: past this, re-summarize everything once
    "read_ledger_max": 80,  # compaction_read_ledger: newest paths kept when a session reads more files
    "rule_result_chars": 400,   # rule_compaction: head of each older tool output that is kept
    "rule_text_chars": 300,     # rule_compaction: head of each older assistant text that is kept
    "rule_arg_chars": 300,      # rule_compaction: longer string arguments of older calls are cut to this
    "observe_trigger_frac": 0.4,  # observational_memory: observe once the span before the tail passes this share of the trigger
    "reflect_tokens": 3_000,      # observational_memory: merge the log once it passes this
    "rule_keep_unused_chars": 8_000,  # rule_compaction: keep whole (up to this many chars, newest first) outputs no later action used (context-round27.md)
    "user_messages_chars": 6_000,  # keep_user_messages: budget for earlier user messages, newest kept whole first
    "clear_pressure_frac": 0.5,  # cost_aware_clearing: above this share of the window every clear is made (0.45 to 1.0 measured the same; 0.3 lost the checklist saving)
    "check_user_claims": True,  # summary_provenance: mark summary sentences that attribute to the user what no user message says
    "clear_horizon": 25,
    "ledger_writes": False,      # summary compaction: also list every file written or edited this session (context-round54.md)
    "evict_keep_reused": False,  # eviction and clearing: keep a result whose values the newest action or several later actions used (context-round48.md)
    "evict_reuse_min": 2,        # evict_keep_reused: later actions using it that mark it as in reuse
    "clear_trim_head": False,  # cost_aware_clearing: drop early results from a clear batch when clearing them costs more than they free (context-round44.md)
    "clear_skip_tools": "",    # clearing and eviction: tools whose results are never cleared, comma or semicolon separated (e.g. load_skill; context-round46.md)
    "cost_gate_evictions": True,  # cost_aware_clearing: also gate episode evictions (False: gate only age-based clearing)      # cost_aware_clearing: at most this many turns are counted as left to recoup a clear
    "rule_carry": False,       # rule_guard + memory_folder: carry the user's path rules to later sessions in the same repo (context-round63.md)
    "rule_carry_max": 20,      # rule_carry: newest rules kept per repository
    "rule_guard_holds": 2,     # rule_guard: times one (tool, path) is held before it runs (2: a blind retry of an error still gets one more restatement, context-round29.md)
    "rule_target_frac": 0.5,    # rule_compaction: if still above this share of the compaction trigger, drop the oldest turns
    "repo_map_tokens": 0,      # repo_map: cap on the start-of-session map; 0 = none (a 1k map cost +4-14% on bugfix with no gain, context-round20.md)
    "repo_map_live": True,     # repo_map: after each tool result, list where its symbols are defined
    "repo_map_live_max": 6,    # repo_map: most definition sites per note
    "evict_requires_use": True,  # episode_eviction: evict a result only once a later action carries one of its identifiers (context-round9.md)
    "evict_max_age": 0,      # evict_requires_use: evict an unused result anyway after this many later actions (0 = never)
    "evict_common_min": 4,   # evict_requires_use: identifiers in this many results are boilerplate (0 = off)
    "reset_log": True,       # context_reset: include the action log (False = pure discard)
    "reset_log_entries": 40,  # context_reset: most action-log lines kept
}


def param(cfg, name: str):
    return cfg.extra.get(f"context.{name}", DEFAULTS[name])
