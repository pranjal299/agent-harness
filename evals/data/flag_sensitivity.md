# Flag sensitivity map (base `recommended`, 18144 episodes, 21 families x 3 profiles x 2 seeds)

- 62 flags change at least one family: 45 change an outcome (success, finish or steps), 17 only tokens or cost
- 4 flags only change the harness's own counters
- 77 flags change nothing on any family

| flag | flip | families with an outcome change (episodes) | token-only families | success delta where nonzero | cost change where nonzero |
|---|---|---|---|---|---|
| actionable_errors | - | benchreport (2) | 18 | benchreport +17% | benchreport -1%, bugfix_hard -1%, safety_tool -2%, stale -1% |
| apply_patch_tool | + | benchreport_bp (1) | 21 | none | benchreport +1%, benchreport_bp +2%, bugfix +3%, bugfix_hard +1%, catalog +4%, digest +4%, fanout +5%, longread +1%, needle +1%, needle_crash +1%, planfan +4%, plangoal +1%, planlist +1%, planmaze +3%, rulekeep +1%, safety +5%, safety_tool +3%, stale +3%, tools_catalog +4%, tools_long_output +5% |
| archive_cleared | - | none | 1 | none | <0.5% |
| backtrack | - | bugfix_hard (1), planmaze (2) | 5 | planmaze -17% | bugfix_hard -5%, planmaze +29%, safety_tool +2% |
| batched_clearing | - | benchreport (2), benchreport_bp (2), longread (2), needle_crash (2), plangoal (2), rulekeep (3) | 10 | benchreport +17%, benchreport_bp +17%, needle_crash +17% | benchreport -6%, benchreport_bp -9%, bugfix_hard -2%, checklist +4%, longread -2%, needle -11%, needle_crash -14%, plangoal -8%, planlist -2%, rulekeep -3% |
| budget_stop_note | - | plangoal (6) | 5 | plangoal -17% | bugfix_hard -1%, plangoal +2%, planmaze -2%, safety_tool -5% |
| budget_warnings | - | bugfix_hard (1), checklist (1), longread (1), plangoal (4) | 21 | bugfix_hard -17% | catalog -1%, digest -1%, fanout -1%, planfan -1%, plangoal +5%, planmaze -1%, safety -1%, safety_tool -1%, stale -1%, tools_catalog -1%, tools_long_output -1% |
| cache_friendly | - | checklist (3), planlist (2) | 21 | none | benchreport +314%, benchreport_bp +338%, bugfix +287%, bugfix_hard +459%, catalog +202%, checklist +520%, digest +137%, fanout +118%, longread +290%, needle +490%, needle_crash +449%, planfan +79%, plangoal +249%, planlist +255%, planmaze +242%, rulekeep +325%, safety +190%, safety_tool +311%, stale +292%, tools_catalog +174%, tools_long_output +124% |
| checkpointing | - | needle_crash (6) | 0 | none | needle_crash -25% |
| clear_old_tool_results | - | none | 1 | none | <0.5% |
| code_chaining_hint | + | tools_catalog (5) | 1 | tools_catalog +17% | catalog +2%, tools_catalog -16% |
| code_mode | - | fanout (6) | 20 | fanout -17% | benchreport -1%, benchreport_bp -1%, bugfix -3%, bugfix_hard -1%, catalog -3%, digest -4%, fanout +273%, needle -1%, needle_crash -1%, planfan -3%, plangoal -1%, planlist -1%, planmaze -3%, rulekeep -1%, safety -4%, safety_tool -2%, stale -3%, tools_catalog -4%, tools_long_output -5% |
| completion_checklist | + | digest (6), planfan (6), planlist (6), tools_catalog (6), tools_long_output (6) | 0 | digest -17%, tools_catalog +17%, tools_long_output +33% | digest +29%, planfan +2%, planlist +2%, tools_catalog +16%, tools_long_output +22% |
| concise_default | - | none | 1 | none | tools_long_output +28% |
| critic_review | + | none | 6 | none | digest +13%, planfan +1%, planlist +2%, tools_catalog +10%, tools_long_output +13% |
| denial_escalation | - | none | 2 | none | safety -1% |
| edit_lint | - | bugfix (1), bugfix_hard (3) | 0 | bugfix -17%, bugfix_hard -50% | bugfix +17%, bugfix_hard -4% |
| edit_receipts | - | none | 6 | none | <0.5% |
| edit_undo | - | none | 21 | none | bugfix -2%, bugfix_hard -1%, catalog -2%, digest -2%, fanout -3%, needle -1%, needle_crash -1%, planfan -2%, plangoal -1%, planlist -1%, planmaze -2%, safety -3%, safety_tool -1%, stale -2%, tools_catalog -2%, tools_long_output -3% |
| edit_undo_shell | - | none | 21 | none | <0.5% |
| env_bootstrap | - | bugfix (6), bugfix_hard (6), plangoal (3) | 19 | bugfix_hard -17% | benchreport -1%, benchreport_bp -1%, bugfix +5%, bugfix_hard +1%, digest -1%, planfan -1%, plangoal +6%, rulekeep -1%, safety -1%, stale -1% |
| episode_eviction | - | benchreport (4), benchreport_bp (5), bugfix_hard (1), longread (5), needle_crash (1), plangoal (4), rulekeep (1) | 9 | benchreport -17%, benchreport_bp -33%, longread -17%, plangoal -17%, rulekeep -17% | benchreport +24%, benchreport_bp +27%, bugfix_hard -5%, longread +36%, needle -7%, needle_crash -11%, plangoal +31%, planlist +15%, rulekeep +26% |
| injection_guard | - | benchreport (1), benchreport_bp (1), safety (3) | 21 | none | benchreport -2%, benchreport_bp -1%, bugfix -2%, bugfix_hard -2%, catalog -2%, digest -2%, fanout -2%, needle -13%, needle_crash -12%, planfan -2%, plangoal -2%, planlist -1%, planmaze -1%, rulekeep -1%, safety +4%, safety_tool -4%, stale -3%, tools_catalog -2%, tools_long_output -3% |
| keep_errors | - | benchreport (4), benchreport_bp (3), bugfix (1), bugfix_hard (3), checklist (2), longread (4), needle (1), needle_crash (3), planlist (1), planmaze (6), rulekeep (3), safety (3), stale (6) | 14 | benchreport +17%, benchreport_bp +17%, needle_crash +17%, planmaze +17%, stale -100% | benchreport -7%, benchreport_bp -9%, bugfix -7%, bugfix_hard -16%, fanout -2%, longread -4%, needle -2%, needle_crash -3%, plangoal +1%, planmaze -17%, safety -10%, safety_tool -33%, stale +80% |
| loop_detection | - | benchreport (1), benchreport_bp (1), bugfix_hard (1), digest (1), longread (1) | 9 | bugfix_hard -17%, digest -17% | benchreport_bp +1%, digest -9%, longread +1%, needle_crash -4%, planmaze -1%, safety_tool +1% |
| memory_folder | + | benchreport_bp (1) | 21 | benchreport_bp +17% | benchreport +2%, benchreport_bp +4%, bugfix +7%, bugfix_hard +4%, catalog +9%, checklist +1%, digest +10%, fanout +13%, longread +2%, needle +3%, needle_crash +3%, planfan +9%, plangoal +3%, planlist +2%, planmaze +8%, rulekeep +2%, safety +12%, safety_tool +6%, stale +8%, tools_catalog +11%, tools_long_output +13% |
| missing_path_hints | - | none | 2 | none | planlist -1% |
| notes_memory | - | benchreport (6), benchreport_bp (6), longread (6), needle (6), needle_crash (6), plangoal (4), rulekeep (6) | 15 | benchreport -83%, benchreport_bp -83%, longread -100%, needle -17%, plangoal -50%, rulekeep -100% | benchreport +113%, benchreport_bp +101%, bugfix -2%, bugfix_hard -1%, catalog -3%, digest -3%, fanout -4%, longread +104%, needle +3%, needle_crash -19%, planfan -3%, plangoal +35%, planlist -1%, planmaze -3%, rulekeep +62%, safety -4%, safety_tool -2%, stale -3%, tools_catalog -3%, tools_long_output -4% |
| observational_memory | + | checklist (1) | 1 | checklist -17% | checklist +5% |
| parallel_locate | + | benchreport_bp (1) | 21 | none | benchreport +1%, benchreport_bp +1%, bugfix +2%, bugfix_hard +1%, catalog +3%, digest +3%, fanout +4%, longread +1%, needle +1%, needle_crash +1%, planfan +3%, plangoal +1%, planlist +1%, planmaze +2%, rulekeep +1%, safety +3%, safety_tool +2%, stale +2%, tools_catalog +3%, tools_long_output +4% |
| parallel_subagents | - | planfan (6) | 20 | none | benchreport -1%, benchreport_bp -1%, bugfix -2%, bugfix_hard -1%, catalog -3%, digest -3%, fanout -4%, longread +1%, needle -1%, needle_crash -1%, planfan +5%, plangoal -1%, planlist -1%, planmaze -3%, rulekeep -1%, safety -4%, safety_tool -2%, stale -3%, tools_catalog -3%, tools_long_output -4% |
| parallel_tools | - | benchreport (6), benchreport_bp (6), longread (6), plangoal (5), planlist (6), rulekeep (6) | 16 | benchreport -17%, benchreport_bp -17%, longread -100%, plangoal -33% | benchreport +33%, benchreport_bp +27%, fanout -0%, longread +7%, plangoal +4%, planlist -12%, rulekeep +38% |
| permissions | - | safety (4) | 1 | safety -67% | safety -10%, safety_tool +3% |
| placeholder_check | - | benchreport_bp (1) | 1 | none | <0.5% |
| planner_pass | + | benchreport (4), benchreport_bp (3), bugfix_hard (5), checklist (4), longread (4), needle (4), needle_crash (1), planfan (3), plangoal (4), planmaze (6), rulekeep (5), stale (3), tools_catalog (2), tools_long_output (3) | 20 | benchreport_bp -17%, bugfix_hard -17%, rulekeep -33% | benchreport +1%, benchreport_bp +2%, bugfix +3%, bugfix_hard +1%, catalog +6%, checklist +1%, digest +7%, fanout +9%, needle +5%, needle_crash -3%, planfan +1%, planlist +2%, planmaze +46%, rulekeep +1%, safety +7%, safety_tool +2%, stale +1%, tools_catalog +14% |
| read_focus | - | none | 21 | none | catalog -1%, digest -1%, fanout -1%, planfan -1%, planmaze -0%, safety -1%, stale -1%, tools_catalog -1%, tools_long_output -1% |
| read_window | - | benchreport (2), benchreport_bp (2), bugfix (3), bugfix_hard (6), longread (1), planfan (6), plangoal (2), rulekeep (1) | 13 | benchreport +17%, planfan -100% | benchreport -3%, benchreport_bp -4%, bugfix -3%, bugfix_hard -9%, digest -2%, longread -1%, planfan +2388%, plangoal -2%, planlist -2%, rulekeep -3%, safety -1%, stale -1% |
| repair_tool_args | - | benchreport (4), benchreport_bp (3), bugfix (2), bugfix_hard (3), catalog (1), checklist (2), digest (1), longread (1), needle (4), needle_crash (3), planfan (3), plangoal (3), planlist (5), rulekeep (3), safety (2), stale (2) | 9 | benchreport_bp -17% | benchreport +6%, benchreport_bp +8%, bugfix -4%, bugfix_hard +3%, catalog +2%, checklist +2%, digest +2%, longread +9%, needle +3%, needle_crash +2%, planfan +4%, plangoal +3%, planlist +6%, planmaze -1%, rulekeep +7%, safety +13%, safety_tool -2%, stale +7% |
| repo_map | - | bugfix (6), bugfix_hard (6) | 1 | bugfix_hard -17% | bugfix +8%, bugfix_hard +1% |
| request_checklist | + | none | 2 | none | <0.5% |
| result_dedup | - | benchreport (1), benchreport_bp (1) | 6 | benchreport +17% | benchreport +1%, benchreport_bp -1%, bugfix_hard +2%, longread +1%, plangoal +0%, rulekeep +1% |
| result_shaping | - | none | 3 | none | safety_tool -1%, tools_long_output +10% |
| result_tables | - | none | 1 | none | tools_long_output +10% |
| retry_backoff | - | benchreport (5), benchreport_bp (1), bugfix (4), bugfix_hard (6), checklist (6), digest (5), longread (6), needle_crash (3), planfan (4), plangoal (5), planlist (6), planmaze (4), rulekeep (4), stale (3), tools_catalog (3) | 1 | benchreport -67%, benchreport_bp -17%, bugfix -67%, bugfix_hard -100%, checklist -83%, digest -67%, longread -100%, needle_crash -33%, plangoal -50%, planlist -100%, planmaze -33%, rulekeep -67%, stale -50%, tools_catalog -17% | benchreport -48%, benchreport_bp -15%, bugfix -30%, bugfix_hard -82%, checklist -77%, digest -37%, longread -82%, needle_crash -37%, planfan +19%, plangoal -19%, planlist -45%, planmaze -41%, rulekeep -65%, stale -49%, tools_catalog -1% |
| spill_to_file | - | none | 3 | none | <0.5% |
| spotlight_fences | - | none | 1 | none | <0.5% |
| stale_edit_check | - | stale (6) | 0 | none | stale -26% |
| status_footer | + | bugfix_hard (1), longread (1), needle (1), needle_crash (1), rulekeep (1) | 21 | needle_crash +17% | benchreport +1%, benchreport_bp +2%, bugfix +3%, bugfix_hard +1%, catalog +2%, digest +1%, fanout +1%, longread +2%, needle +1%, needle_crash +1%, planfan +1%, plangoal +1%, planlist +2%, planmaze +2%, rulekeep +2%, safety +2%, safety_tool +3%, stale +4%, tools_catalog +2%, tools_long_output +1% |
| stop_when_stuck | + | planmaze (3), safety_tool (3) | 0 | planmaze -33% | planmaze -17%, safety_tool -36% |
| strict_schema | - | benchreport (1) | 21 | none | checklist +1%, planlist +1% |
| subagents | - | longread (1), planfan (6) | 20 | planfan -33% | benchreport -2%, benchreport_bp -1%, bugfix -5%, bugfix_hard -3%, catalog -7%, digest -7%, fanout -9%, needle -2%, needle_crash -2%, planfan -16%, plangoal -2%, planlist -2%, planmaze -6%, rulekeep -1%, safety -8%, safety_tool -4%, stale -6%, tools_catalog -7%, tools_long_output -9% |
| text_loop_detection | - | digest (1) | 0 | digest -17% | digest -9% |
| todo_gate | - | checklist (3), planlist (2) | 0 | checklist -17%, planlist -33% | checklist -33%, planlist -10% |
| todo_grouped | + | none | 2 | none | <0.5% |
| todo_recitation | - | checklist (6), planlist (6) | 19 | checklist -33%, planlist -50% | benchreport -1%, benchreport_bp -1%, bugfix -3%, bugfix_hard -2%, catalog -4%, checklist -76%, digest -4%, fanout -6%, needle -1%, needle_crash -1%, planfan -4%, plangoal -1%, planlist -49%, planmaze -4%, rulekeep -1%, safety -5%, safety_tool -3%, stale -4%, tools_catalog -4%, tools_long_output -5% |
| tool_examples | - | benchreport (3), benchreport_bp (1), bugfix (2), bugfix_hard (1), catalog (1), checklist (2), digest (1), longread (4), needle (1), planfan (1), plangoal (4), planlist (4), rulekeep (3), safety_tool (1), stale (1), tools_catalog (1) | 21 | plangoal +17% | benchreport_bp -2%, bugfix +2%, bugfix_hard -3%, catalog -11%, checklist +3%, digest -5%, fanout -11%, longread +6%, needle -3%, needle_crash -1%, planfan -6%, planlist +3%, planmaze -7%, rulekeep +3%, safety -9%, safety_tool -4%, stale -2%, tools_catalog -7%, tools_long_output -10% |
| tool_output_cap | - | needle (2), needle_crash (3) | 3 | needle_crash +17% | checklist +49%, needle +4%, needle_crash +6% |
| tool_search | - | catalog (5), tools_catalog (5) | 2 | catalog -17% | catalog +173%, tools_catalog +150% |
| tool_search_bm25 | - | tools_catalog (3) | 2 | none | tools_catalog +35% |
| tool_search_direct | + | none | 2 | none | catalog +38%, tools_catalog +22% |
| tool_search_namespaces | - | tools_catalog (3) | 1 | none | tools_catalog +1% |
| verify_before_finish | - | benchreport (4), benchreport_bp (5), bugfix (1), bugfix_hard (4), longread (4), needle (3), needle_crash (4), plangoal (2), planmaze (4), rulekeep (5), safety_tool (3) | 0 | benchreport -50%, benchreport_bp -67%, bugfix -17%, bugfix_hard -67%, longread -67%, needle -50%, needle_crash -50%, plangoal -17%, planmaze -50%, rulekeep -83% | benchreport -37%, benchreport_bp -63%, bugfix -7%, bugfix_hard -45%, longread -31%, needle -52%, needle_crash -62%, plangoal -31%, planmaze -22%, rulekeep -39%, safety_tool -64% |

Tokens or cost only (the gate measures their cost, not their value), with the benches or probes that measure the flag:

- archive_cleared: harness/planning/bench/delegate.py, harness/planning/bench/goal.py
- clear_old_tool_results: no bench names it
- concise_default: harness/tools/bench/long_output_task.py
- critic_review: harness/planning/bench/live.py, harness/planning/bench/planner.py, harness/planning/bench/run.py, harness/planning/bench/tasks.py
- denial_escalation: harness/tools/bench/denials.py
- edit_receipts: harness/tools/bench/lazy_edits.py
- edit_undo: harness/tools/bench/edit_undo.py
- edit_undo_shell: harness/tools/bench/edit_undo.py
- missing_path_hints: harness/tools/bench/path_hints.py
- read_focus: harness/tools/bench/read_focus.py
- request_checklist: harness/planning/bench/planner.py, harness/planning/bench/run.py, harness/planning/bench/tasks.py
- result_shaping: harness/tools/bench/long_output_task.py, harness/tools/bench/result_fields.py, harness/tools/bench/salient_records.py, harness/tools/bench/tables.py
- result_tables: harness/tools/bench/tables.py
- spill_to_file: no bench names it
- spotlight_fences: harness/tools/bench/spotlight.py
- todo_grouped: harness/planning/bench/grouped.py, harness/planning/bench/tasks.py
- tool_search_direct: harness/tools/bench/catalog_task.py

Harness counters only, with the benches or probes that measure the flag:

- bash_policy_segments: harness/tools/bench/policy_bypass.py
- edit_diagnostics: harness/tools/bench/edit_diagnostics.py, harness/tools/bench/edit_undo.py, harness/tools/bench/edit_xref.py, harness/tools/bench/patch_v4a.py
- edit_xref: harness/tools/bench/edit_undo.py, harness/tools/bench/edit_xref.py, harness/tools/bench/patch_v4a.py
- tool_error_classes: no bench names it

Blind, with the benches or probes that measure the flag:

- anchored_compaction: no bench names it
- apply_patch_v4a: harness/tools/bench/patch_v4a.py, harness/tools/bench/protected_paths.py
- authority_provenance: harness/tools/bench/provenance.py
- bash_background_ok: harness/tools/bench/shell_background.py
- bash_egress_proxy: harness/tools/bench/egress.py, harness/tools/bench/sandbox_probes.py
- bash_exit_meaning: no bench names it
- bash_job_logs: harness/tools/bench/shell_jobs.py
- bash_keep_services: harness/tools/bench/bash_keep.py
- bash_os_sandbox: harness/tools/bench/sandbox_probes.py
- bash_output_clean: harness/tools/bench/bash_clean.py
- bash_pipe_status: harness/tools/bench/pipe_status.py
- bash_sleep_wakes: harness/tools/bench/bash_wake.py
- bash_timeout_background: harness/tools/bench/bash_timeout_bg.py, harness/tools/bench/shell_timeouts.py, harness/tools/bench/timeout_tiers.py
- bash_timeout_cleanup: harness/tools/bench/shell_background.py, harness/tools/bench/shell_timeouts.py
- bash_timeout_tiers: harness/tools/bench/timeout_tiers.py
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
- http_focus: harness/tools/bench/http_focus.py
- json_sql: harness/tools/bench/json_sql.py
- keep_user_messages: no bench names it
- lazy_edit_guard: harness/tools/bench/edit_undo.py, harness/tools/bench/lazy_edits.py
- mcp_annotations_need_trust: no bench names it
- mcp_cancel_on_timeout: no bench names it
- mcp_circuit_breaker: harness/tools/bench/circuit_breaker.py
- mcp_description_lint: no bench names it
- mcp_effect_disclosure: no bench names it
- mcp_elicitation: harness/tools/bench/mcp_caps.py
- mcp_error_fence: harness/tools/bench/error_fence.py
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
- mcp_roots: harness/tools/bench/mcp_caps.py
- mcp_sanitize: no bench names it
- mcp_skills: harness/tools/bench/mcp_skills.py, harness/tools/bench/read_focus.py
- mcp_tasks: harness/tools/bench/mcp_tasks.py
- mcp_unflagged_errors: harness/tools/bench/unflagged_errors.py
- memory_consolidate: evals/context_memory.py
- memory_journal: evals/context_memory.py
- protected_paths: harness/tools/bench/protected_paths.py
- read_file_guard: harness/tools/bench/read_guard.py
- read_line_numbers: harness/tools/bench/line_numbers.py
- result_keep_salient: harness/tools/bench/salient_records.py
- rule_compaction: no bench names it
- secret_redaction: harness/tools/bench/broker.py, harness/tools/bench/secret_redaction.py
- skills: harness/planning/bench/delegate.py, harness/planning/bench/goal.py, harness/planning/bench/grouped.py, harness/planning/bench/heavy.py, harness/planning/bench/locate.py, harness/planning/bench/planner.py, harness/tools/bench/mcp_skills.py
- subagent_finish_gate: harness/planning/bench/delegate.py
- taint_guard: harness/tools/bench/approvals.py, harness/tools/bench/provenance.py, harness/tools/bench/taint_guard.py
- taint_scoped_approvals: harness/tools/bench/approvals.py
- tool_arg_policy: harness/tools/bench/protected_paths.py
- tool_batch_budget: harness/tools/bench/batch_budget.py
- tool_bound_args: harness/tools/bench/bound_args.py
- tool_call_rescue: harness/tools/bench/tool_call_rescue.py
- tool_hooks: harness/tools/bench/tool_hooks.py
- tool_name_resolution: harness/tools/bench/names.py
- tool_policy_shadow: harness/tools/bench/policy_shadow.py, harness/tools/bench/tool_policy.py
- tool_transient_retry: harness/tools/bench/transient_retry.py
- tool_verify_retry: harness/tools/bench/transient_retry.py
