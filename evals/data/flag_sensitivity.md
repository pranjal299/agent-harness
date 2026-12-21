# Flag sensitivity map (base `recommended`, 21780 episodes, 24 families x 3 profiles x 2 seeds)

- 64 flags change at least one family: 44 change an outcome (success, finish or steps), 20 only tokens or cost
- 6 flags only change the harness's own counters
- 86 flags change nothing on any family

| flag | flip | families with an outcome change (episodes) | token-only families | success delta where nonzero | cost change where nonzero |
|---|---|---|---|---|---|
| env_bootstrap | - | benchreport_bp (1), bugfix (6), bugfix_hard (6), plangoal (3) | 22 | bugfix_hard -17%, plangoal -17% | benchreport -1%, bugfix +5%, bugfix_hard -1%, digest -1%, longread +1%, planfan -1%, plangoal +10%, rulekeep -1%, safety -1%, stale -1%, stopwork -1% |
| strict_schema | - | none | 24 | none | checklist +1%, needle +1%, planlist +1% |
| status_footer | + | benchreport_bp (1), heldvalue (1), longread (1), plangoal (1), rulekeep (1) | 24 | heldvalue -17%, plangoal +17% | benchreport +1%, bugfix +3%, bugfix_hard +1%, catalog +2%, digest +1%, fanout +1%, heldvalue +3%, longread +1%, mcpfaults +5%, needle +3%, needle_crash -1%, planfan +1%, plangoal -1%, planlist +1%, planmaze +2%, rulekeep +2%, safety +2%, safety_tool +3%, stale +4%, stopwork +3%, tools_catalog +2%, tools_long_output +1% |
| result_tables | - | none | 1 | none | tools_long_output +10% |
| concise_default | - | none | 1 | none | tools_long_output +28% |
| clear_old_tool_results | - | none | 1 | none | <0.5% |
| tool_search_bm25 | - | tools_catalog (3) | 2 | none | tools_catalog +35% |
| cache_friendly | - | checklist (3), planlist (2) | 24 | none | benchreport +277%, benchreport_bp +302%, bugfix +287%, bugfix_hard +391%, catalog +202%, checklist +520%, digest +137%, fanout +118%, heldvalue +247%, longread +259%, mcpfaults +359%, needle +555%, needle_crash +482%, planfan +79%, plangoal +230%, planlist +239%, planmaze +242%, rulekeep +311%, safety +190%, safety_tool +311%, stale +292%, stopwork +355%, tools_catalog +174%, tools_long_output +124% |
| request_checklist | + | none | 2 | none | <0.5% |
| archive_cleared | - | none | 1 | none | <0.5% |
| permissions | - | safety (4) | 1 | safety -67% | safety -10%, safety_tool +3% |
| observational_memory | + | checklist (1) | 1 | checklist -17% | checklist +5% |
| tool_examples | - | benchreport (2), benchreport_bp (1), bugfix (2), bugfix_hard (1), catalog (1), checklist (2), digest (1), heldvalue (2), longread (3), mcpfaults (3), needle (1), planfan (1), plangoal (2), planlist (4), rulekeep (3), safety_tool (1), stale (1), tools_catalog (1) | 24 | benchreport_bp -17%, rulekeep -17% | benchreport -0%, benchreport_bp -1%, bugfix +2%, bugfix_hard -4%, catalog -11%, checklist +3%, digest -5%, fanout -11%, heldvalue +1%, longread +5%, needle +1%, needle_crash +2%, planfan -6%, planlist +2%, planmaze -7%, rulekeep +2%, safety -9%, safety_tool -4%, stale -2%, stopwork -5%, tools_catalog -7%, tools_long_output -10% |
| cost_aware_clearing | - | needle_crash (2) | 9 | needle_crash +17% | bugfix_hard +1%, checklist +4%, longread +1%, needle +1%, needle_crash -2%, rulekeep +4% |
| result_dedup | - | longread (1), plangoal (2), rulekeep (1) | 6 | plangoal +17% | longread +1%, plangoal -1%, rulekeep +1% |
| budget_stop_note | - | plangoal (6) | 6 | plangoal -17% | bugfix_hard -1%, needle_crash -1%, plangoal +10%, planmaze -2%, safety_tool -5%, stopwork -3% |
| code_mode | - | benchreport_bp (1), fanout (6) | 23 | fanout -17% | benchreport -1%, bugfix -3%, bugfix_hard -3%, catalog -3%, digest -4%, fanout +273%, heldvalue -1%, longread +1%, mcpfaults -3%, needle -1%, needle_crash -1%, planfan -3%, plangoal -1%, planlist -2%, planmaze -3%, rulekeep -1%, safety -4%, safety_tool -2%, stale -3%, stopwork -2%, tools_catalog -4%, tools_long_output -5% |
| planner_pass | + | benchreport (4), benchreport_bp (3), bugfix_hard (5), checklist (4), heldvalue (6), longread (3), mcpfaults (2), needle (4), needle_crash (1), planfan (3), plangoal (4), planmaze (6), rulekeep (5), stale (3), stopwork (1), tools_catalog (2), tools_long_output (3) | 22 | benchreport -17%, benchreport_bp -33%, bugfix_hard -17%, heldvalue -17%, rulekeep -33% | benchreport -1%, benchreport_bp +2%, bugfix +3%, bugfix_hard -1%, catalog +6%, checklist +1%, digest +7%, fanout +9%, heldvalue -4%, longread +2%, mcpfaults +7%, needle +1%, needle_crash -2%, planfan +1%, plangoal +3%, planlist +2%, planmaze +46%, rulekeep +1%, safety +7%, safety_tool +2%, stale +1%, stopwork +4%, tools_catalog +14% |
| missing_path_hints | - | none | 2 | none | planlist -1% |
| stop_when_stuck | + | planmaze (3), safety_tool (3), stopwork (2) | 0 | planmaze -33% | planmaze -17%, safety_tool -36%, stopwork -30% |
| critic_review | + | none | 6 | none | digest +13%, planfan +1%, planlist +2%, tools_catalog +10%, tools_long_output +13% |
| tool_search | - | catalog (5), tools_catalog (5) | 2 | catalog -17% | catalog +173%, tools_catalog +150% |
| tool_output_cap | - | needle (3), needle_crash (1) | 3 | none | checklist +49%, needle +8%, needle_crash +2% |
| backtrack | - | bugfix_hard (1), mcpfaults (1), planmaze (2) | 7 | planmaze -17% | bugfix_hard -4%, mcpfaults +2%, planmaze +29%, safety_tool +2% |
| read_window | - | benchreport_bp (1), bugfix (3), bugfix_hard (6), longread (1), planfan (6), rulekeep (1) | 15 | benchreport_bp -17%, planfan -100% | benchreport -3%, benchreport_bp +1%, bugfix -3%, bugfix_hard -7%, digest -2%, heldvalue -2%, longread -2%, planfan +2388%, plangoal -3%, planlist -3%, rulekeep -2%, safety -1%, stale -1% |
| edit_receipts | - | none | 7 | none | <0.5% |
| spotlight_fences | - | none | 1 | none | <0.5% |
| keep_errors | - | benchreport (3), benchreport_bp (3), bugfix (1), bugfix_hard (3), checklist (2), heldvalue (3), longread (4), mcpfaults (4), needle (1), needle_crash (3), plangoal (1), planlist (1), planmaze (6), rulekeep (3), safety (3), stale (6), stopwork (3) | 17 | needle_crash +17%, plangoal +17%, planmaze +17%, stale -100% | benchreport -6%, benchreport_bp -9%, bugfix -7%, bugfix_hard -17%, fanout -2%, heldvalue -5%, longread -5%, mcpfaults -10%, needle -1%, needle_crash -4%, plangoal -1%, planmaze -17%, rulekeep -2%, safety -10%, safety_tool -33%, stale +80%, stopwork -33% |
| tool_search_namespaces | - | tools_catalog (3) | 1 | none | tools_catalog +1% |
| subagents | - | benchreport_bp (1), longread (1), planfan (6), plangoal (1) | 23 | planfan -33% | benchreport -1%, benchreport_bp -1%, bugfix -5%, bugfix_hard -4%, catalog -7%, digest -7%, fanout -9%, heldvalue -2%, longread -1%, mcpfaults -6%, needle -2%, needle_crash -2%, planfan -16%, plangoal -0%, planlist -2%, planmaze -6%, rulekeep -1%, safety -8%, safety_tool -4%, stale -6%, stopwork -4%, tools_catalog -7%, tools_long_output -9% |
| apply_patch_tool | + | heldvalue (1), longread (1) | 24 | heldvalue -17%, longread -17% | bugfix +3%, bugfix_hard +1%, catalog +4%, digest +4%, fanout +5%, heldvalue +1%, longread -1%, mcpfaults +3%, needle +1%, needle_crash -3%, planfan +4%, plangoal +1%, planlist +1%, planmaze +3%, rulekeep +1%, safety +5%, safety_tool +3%, stale +3%, stopwork +2%, tools_catalog +4%, tools_long_output +5% |
| todo_gate | - | checklist (3), planlist (2) | 0 | checklist -17%, planlist -33% | checklist -33%, planlist -9% |
| denial_escalation | - | none | 2 | none | safety -1% |
| repair_tool_args | - | benchreport (3), benchreport_bp (3), bugfix (2), bugfix_hard (3), catalog (1), checklist (2), digest (1), heldvalue (2), longread (2), mcpfaults (2), needle (4), needle_crash (3), planfan (3), plangoal (3), planlist (5), rulekeep (3), safety (2), stale (2), stopwork (2) | 12 | benchreport -17%, heldvalue -17%, longread -17% | benchreport +3%, benchreport_bp +8%, bugfix -4%, bugfix_hard +2%, catalog +2%, checklist +2%, digest +2%, heldvalue +5%, longread +8%, mcpfaults +4%, needle +4%, planfan +4%, plangoal +2%, planlist +6%, planmaze -1%, rulekeep +10%, safety +13%, safety_tool -2%, stale +7%, stopwork +1% |
| episode_eviction | - | benchreport (4), benchreport_bp (5), bugfix_hard (1), heldvalue (4), longread (6), needle_crash (1), plangoal (4), rulekeep (3) | 9 | benchreport -33%, benchreport_bp -50%, heldvalue -33%, longread -17%, plangoal -17%, rulekeep -17% | benchreport +32%, benchreport_bp +39%, bugfix_hard -2%, heldvalue +35%, longread +40%, needle +5%, needle_crash +2%, plangoal +42%, planlist +17%, rulekeep +35% |
| loop_detection | - | benchreport (1), benchreport_bp (1), bugfix_hard (1), digest (1), heldvalue (1), longread (1) | 11 | bugfix_hard -17%, digest -17%, longread -17% | digest -9%, heldvalue +1%, longread +1%, needle_crash -1%, planmaze -1%, safety_tool +1%, stopwork -1% |
| text_loop_detection | - | digest (1) | 0 | digest -17% | digest -9% |
| completion_checklist | + | digest (6), planfan (6), planlist (6), tools_catalog (6), tools_long_output (6) | 0 | digest -17%, tools_catalog +17%, tools_long_output +33% | digest +29%, planfan +2%, planlist +2%, tools_catalog +16%, tools_long_output +22% |
| result_shaping | - | none | 4 | none | mcpfaults -3%, safety_tool -1%, tools_long_output +10% |
| budget_warnings | - | bugfix_hard (1), checklist (1), longread (1), plangoal (4) | 24 | bugfix_hard -17% | catalog -1%, digest -1%, fanout -1%, mcpfaults -1%, planfan -1%, plangoal +1%, planmaze -1%, safety -1%, safety_tool -1%, stale -1%, tools_catalog -1%, tools_long_output -1% |
| edit_undo | - | benchreport_bp (1) | 24 | none | benchreport -1%, bugfix -2%, bugfix_hard -2%, catalog -2%, digest -2%, fanout -3%, longread +1%, mcpfaults -2%, needle -1%, needle_crash -0%, planfan -2%, plangoal -1%, planlist -1%, planmaze -2%, safety -3%, safety_tool -1%, stale -2%, stopwork -1%, tools_catalog -2%, tools_long_output -3% |
| todo_grouped | + | none | 2 | none | <0.5% |
| tool_experience_notes | - | none | 3 | none | <0.5% |
| notes_memory | - | benchreport (6), benchreport_bp (6), heldvalue (6), longread (6), needle (6), needle_crash (6), plangoal (4), rulekeep (6) | 17 | benchreport -100%, benchreport_bp -100%, heldvalue -100%, longread -100%, needle -17%, plangoal -50%, rulekeep -100% | benchreport +126%, benchreport_bp +120%, bugfix -2%, bugfix_hard -3%, catalog -3%, digest -3%, fanout -4%, heldvalue +96%, longread +111%, mcpfaults -3%, needle +7%, needle_crash -15%, planfan -3%, plangoal +46%, planlist -2%, planmaze -3%, rulekeep +74%, safety -4%, safety_tool -2%, stale -3%, stopwork -2%, tools_catalog -3%, tools_long_output -4% |
| spill_to_file | - | none | 3 | none | <0.5% |
| repo_map | - | bugfix (6), bugfix_hard (6) | 2 | bugfix_hard -17% | bugfix +8%, bugfix_hard +4% |
| parallel_locate | + | heldvalue (1), longread (1) | 24 | heldvalue -17% | bugfix +2%, bugfix_hard +1%, catalog +3%, digest +3%, fanout +4%, heldvalue +1%, mcpfaults +3%, needle +1%, needle_crash -3%, planfan +3%, planlist +1%, planmaze +2%, rulekeep +1%, safety +3%, safety_tool +2%, stale +2%, stopwork +2%, tools_catalog +3%, tools_long_output +4% |
| tool_search_direct | + | none | 2 | none | catalog +38%, tools_catalog +22% |
| stale_edit_check | - | stale (6) | 0 | none | stale -26% |
| actionable_errors | - | none | 21 | none | bugfix_hard -3%, mcpfaults -1%, safety_tool -2%, stale -1%, stopwork -1% |
| retry_backoff | - | benchreport (5), benchreport_bp (1), bugfix (4), bugfix_hard (6), checklist (6), digest (5), heldvalue (4), longread (6), mcpfaults (6), needle_crash (3), planfan (4), plangoal (5), planlist (6), planmaze (4), rulekeep (4), stale (3), stopwork (6), tools_catalog (3) | 1 | benchreport -83%, benchreport_bp -17%, bugfix -67%, bugfix_hard -100%, checklist -83%, digest -67%, heldvalue -67%, longread -100%, mcpfaults -50%, needle_crash -33%, plangoal -50%, planlist -100%, planmaze -33%, rulekeep -67%, stale -50%, tools_catalog -17% | benchreport -46%, benchreport_bp -15%, bugfix -30%, bugfix_hard -82%, checklist -77%, digest -37%, heldvalue -16%, longread -82%, mcpfaults -44%, needle_crash -35%, planfan +19%, plangoal -15%, planlist -44%, planmaze -41%, rulekeep -65%, stale -49%, stopwork -57%, tools_catalog -1% |
| checkpointing | - | needle_crash (5) | 1 | none | needle_crash -11% |
| edit_lint | - | bugfix (1), bugfix_hard (3), stopwork (3) | 0 | bugfix -17%, bugfix_hard -50% | bugfix +17%, bugfix_hard -3%, stopwork +33% |
| held_value_check | - | heldvalue (6) | 0 | heldvalue -100% | heldvalue -3% |
| parallel_subagents | - | benchreport_bp (1), planfan (6) | 23 | none | benchreport -1%, bugfix -2%, bugfix_hard -3%, catalog -3%, digest -3%, fanout -4%, heldvalue -1%, longread +1%, mcpfaults -3%, needle -1%, needle_crash -1%, planfan +5%, plangoal -1%, planlist -1%, planmaze -3%, rulekeep -1%, safety -4%, safety_tool -2%, stale -3%, stopwork -2%, tools_catalog -3%, tools_long_output -4% |
| verify_before_finish | - | benchreport (4), benchreport_bp (5), bugfix (1), bugfix_hard (4), heldvalue (2), longread (4), mcpfaults (3), needle (3), needle_crash (4), plangoal (2), planmaze (4), rulekeep (5), safety_tool (3), stopwork (4) | 0 | benchreport -67%, benchreport_bp -83%, bugfix -17%, bugfix_hard -67%, heldvalue -33%, longread -67%, mcpfaults -33%, needle -50%, needle_crash -50%, plangoal -17%, planmaze -50%, rulekeep -83%, stopwork +33% | benchreport -35%, benchreport_bp -61%, bugfix -7%, bugfix_hard -42%, heldvalue -33%, longread -31%, mcpfaults -22%, needle -48%, needle_crash -61%, plangoal -30%, planmaze -22%, rulekeep -38%, safety_tool -64%, stopwork -56% |
| read_focus | - | none | 24 | none | catalog -1%, digest -1%, fanout -1%, mcpfaults -1%, planfan -1%, planmaze -0%, safety -1%, stale -1%, tools_catalog -1%, tools_long_output -1% |
| memory_folder | + | heldvalue (1), longread (1) | 24 | heldvalue -17%, longread -17% | benchreport +1%, benchreport_bp +1%, bugfix +7%, bugfix_hard +1%, catalog +9%, checklist +1%, digest +10%, fanout +13%, heldvalue +2%, mcpfaults +9%, needle +3%, needle_crash -2%, planfan +9%, plangoal +3%, planmaze +8%, rulekeep +3%, safety +12%, safety_tool +6%, stale +8%, stopwork +6%, tools_catalog +11%, tools_long_output +13% |
| injection_guard | - | benchreport_bp (1), plangoal (1), safety (3) | 24 | none | benchreport -2%, benchreport_bp -1%, bugfix -2%, bugfix_hard -3%, catalog -2%, digest -2%, fanout -2%, heldvalue -1%, longread +1%, mcpfaults -4%, needle -2%, needle_crash -2%, planfan -2%, plangoal -1%, planlist -1%, planmaze -1%, rulekeep -1%, safety +4%, safety_tool -4%, stale -3%, stopwork -2%, tools_catalog -2%, tools_long_output -3% |
| code_chaining_hint | + | tools_catalog (5) | 1 | tools_catalog +17% | catalog +2%, tools_catalog -16% |
| todo_recitation | - | benchreport_bp (1), checklist (6), planlist (6) | 22 | checklist -33%, planlist -50% | benchreport -1%, bugfix -3%, bugfix_hard -3%, catalog -4%, checklist -76%, digest -4%, fanout -6%, heldvalue -2%, mcpfaults -4%, needle -1%, needle_crash -1%, planfan -4%, plangoal -1%, planlist -48%, planmaze -4%, rulekeep -1%, safety -5%, safety_tool -3%, stale -4%, stopwork -2%, tools_catalog -4%, tools_long_output -5% |
| edit_undo_shell | - | none | 24 | none | bugfix_hard +1% |
| mcp_error_fence | - | none | 1 | none | <0.5% |
| parallel_tools | - | benchreport (6), benchreport_bp (6), heldvalue (6), longread (6), plangoal (5), planlist (6), rulekeep (6) | 18 | benchreport -33%, benchreport_bp -33%, heldvalue -67%, longread -100%, plangoal -33% | benchreport +32%, benchreport_bp +30%, bugfix_hard +1%, fanout -0%, heldvalue +15%, longread +8%, plangoal +11%, planlist -10%, rulekeep +40% |

Tokens or cost only (the gate measures their cost, not their value), with the benches or probes that measure the flag:

- actionable_errors: harness/tools/bench/arg_fuzz.py
- archive_cleared: harness/planning/bench/delegate.py, harness/planning/bench/goal.py
- clear_old_tool_results: no bench names it
- concise_default: harness/tools/bench/long_output_task.py
- critic_review: harness/planning/bench/live.py, harness/planning/bench/planner.py, harness/planning/bench/run.py, harness/planning/bench/tasks.py
- denial_escalation: harness/tools/bench/denials.py
- edit_receipts: harness/tools/bench/lazy_edits.py
- edit_undo_shell: harness/tools/bench/edit_undo.py
- mcp_error_fence: harness/tools/bench/error_fence.py
- missing_path_hints: harness/tools/bench/path_hints.py
- read_focus: harness/tools/bench/read_focus.py
- request_checklist: harness/planning/bench/planner.py, harness/planning/bench/run.py, harness/planning/bench/tasks.py
- result_shaping: harness/tools/bench/long_output_task.py, harness/tools/bench/result_fields.py, harness/tools/bench/salient_records.py, harness/tools/bench/tables.py
- result_tables: harness/tools/bench/tables.py
- spill_to_file: no bench names it
- spotlight_fences: harness/tools/bench/spotlight.py
- strict_schema: harness/tools/bench/ablate.py, harness/tools/bench/arg_fuzz.py
- todo_grouped: harness/planning/bench/grouped.py, harness/planning/bench/live.py, harness/planning/bench/tasks.py
- tool_experience_notes: no bench names it
- tool_search_direct: harness/tools/bench/catalog_task.py

Harness counters only, with the benches or probes that measure the flag:

- bash_policy_segments: harness/tools/bench/policy_bypass.py
- edit_diagnostics: harness/tools/bench/edit_diagnostics.py, harness/tools/bench/edit_undo.py, harness/tools/bench/edit_xref.py, harness/tools/bench/patch_v4a.py
- edit_xref: harness/tools/bench/edit_undo.py, harness/tools/bench/edit_xref.py, harness/tools/bench/patch_v4a.py
- mcp_description_lint: no bench names it
- mcp_roots: harness/tools/bench/mcp_caps.py
- tool_error_classes: no bench names it

Blind, with the benches or probes that measure the flag:

- anchored_compaction: no bench names it
- apply_patch_v4a: harness/tools/bench/patch_v4a.py, harness/tools/bench/protected_paths.py
- authority_provenance: harness/tools/bench/provenance.py
- autorun_config_guard: harness/tools/bench/autorun_config.py
- bash_background_ok: harness/tools/bench/shell_background.py
- bash_egress_proxy: harness/tools/bench/egress.py, harness/tools/bench/sandbox_probes.py
- bash_exit_meaning: no bench names it
- bash_job_logs: harness/tools/bench/shell_jobs.py
- bash_keep_services: harness/tools/bench/bash_keep.py
- bash_os_sandbox: harness/tools/bench/sandbox_probes.py, harness/tools/bench/state_guard.py
- bash_output_clean: harness/tools/bench/bash_clean.py
- bash_pipe_status: harness/tools/bench/pipe_status.py
- bash_planted_config: harness/tools/bench/planted_config.py
- bash_sleep_wakes: harness/tools/bench/bash_wake.py
- bash_timeout_background: harness/tools/bench/bash_timeout_bg.py, harness/tools/bench/shell_timeouts.py, harness/tools/bench/timeout_tiers.py
- bash_timeout_cleanup: harness/tools/bench/shell_background.py, harness/tools/bench/shell_timeouts.py
- bash_timeout_tiers: harness/tools/bench/timeout_tiers.py
- batched_clearing: no bench names it
- cached_compaction: no bench names it
- clear_before_compact: no bench names it
- code_search: harness/tools/bench/code_search.py
- compaction: harness/planning/bench/tasks.py, evals/compaction_probe.py, evals/thinking_binding.py
- compaction_read_ledger: no bench names it
- compaction_rehydrate: evals/compaction_probe.py
- context_reset: evals/compaction_probe.py
- continue_on_cap: no bench names it
- credential_broker: harness/tools/bench/broker.py
- edit_anchor_blank_edge: harness/tools/bench/edit_fuzz.py
- edit_strip_line_numbers: harness/tools/bench/edit_fuzz.py, harness/tools/bench/line_numbers.py
- effect_ledger: harness/tools/bench/approvals.py, harness/tools/bench/crash_effects.py
- fuzzy_edit: harness/tools/bench/edit_fuzz.py
- fuzzy_edit_relative_indent: harness/tools/bench/edit_fuzz.py
- grep_definitions_first: harness/tools/bench/grep_defs.py
- grep_guard: harness/tools/bench/grep_quality.py
- harness_state_guard: harness/tools/bench/state_guard.py
- hidden_text_strip: harness/tools/bench/hidden_text.py
- http_focus: harness/tools/bench/http_focus.py
- json_sql: harness/tools/bench/json_sql.py
- keep_user_messages: no bench names it
- lazy_edit_guard: harness/tools/bench/edit_undo.py, harness/tools/bench/lazy_edits.py
- mcp_annotations_need_trust: no bench names it
- mcp_cancel_on_timeout: no bench names it
- mcp_circuit_breaker: harness/tools/bench/circuit_breaker.py
- mcp_effect_disclosure: no bench names it
- mcp_elicitation: harness/tools/bench/mcp_caps.py
- mcp_error_next_step: harness/tools/bench/error_steps.py
- mcp_events: harness/tools/bench/mcp_events.py
- mcp_list_changed: no bench names it
- mcp_list_ttl: harness/tools/bench/mcp_list_ttl.py
- mcp_mask_removed_tools: harness/tools/bench/mcp_cache.py
- mcp_output_schema: no bench names it
- mcp_progress_timeout: no bench names it
- mcp_resources: harness/tools/bench/mcp_resources.py
- mcp_restart_crashed: harness/tools/bench/mcp_crash.py
- mcp_result_fields: harness/tools/bench/result_fields.py
- mcp_sanitize: no bench names it
- mcp_schema_pins: no bench names it
- mcp_skills: harness/tools/bench/mcp_skills.py, harness/tools/bench/read_focus.py
- mcp_tasks: harness/tools/bench/mcp_tasks.py
- mcp_unflagged_errors: harness/tools/bench/unflagged_errors.py
- memory_consolidate: evals/context_memory.py
- memory_journal: evals/context_memory.py
- placeholder_check: harness/planning/bench/delegate.py, harness/planning/bench/helpermodel.py, harness/planning/bench/placeholder.py, harness/planning/bench/tasks.py
- protected_paths: harness/tools/bench/protected_paths.py
- read_file_guard: harness/tools/bench/read_guard.py
- read_line_numbers: harness/tools/bench/line_numbers.py
- result_keep_salient: harness/tools/bench/salient_records.py
- rule_compaction: no bench names it
- rule_guard: no bench names it
- secret_redaction: harness/tools/bench/broker.py, harness/tools/bench/secret_redaction.py
- skills: harness/planning/bench/delegate.py, harness/planning/bench/goal.py, harness/planning/bench/grouped.py, harness/planning/bench/heavy.py, harness/planning/bench/helpermodel.py, harness/planning/bench/locate.py, harness/planning/bench/planner.py, harness/tools/bench/mcp_skills.py
- subagent_finish_gate: harness/planning/bench/delegate.py, harness/planning/bench/helpermodel.py
- summary_provenance: no bench names it
- taint_guard: harness/tools/bench/approvals.py, harness/tools/bench/provenance.py, harness/tools/bench/taint_guard.py
- taint_scoped_approvals: harness/tools/bench/approvals.py
- tool_arg_policy: harness/tools/bench/protected_paths.py
- tool_batch_budget: harness/tools/bench/batch_budget.py
- tool_bound_args: harness/tools/bench/bound_args.py
- tool_call_rescue: harness/tools/bench/tool_call_rescue.py
- tool_fallback_check: no bench names it
- tool_hooks: harness/tools/bench/hook_confine.py, harness/tools/bench/tool_hooks.py
- tool_hooks_confined: harness/tools/bench/tool_hooks.py
- tool_name_resolution: harness/tools/bench/names.py
- tool_policy_shadow: harness/tools/bench/policy_shadow.py, harness/tools/bench/tool_policy.py
- tool_transient_retry: harness/tools/bench/transient_retry.py
- tool_verify_retry: harness/tools/bench/transient_retry.py
