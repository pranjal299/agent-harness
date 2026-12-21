# Cost-only leave-one-out of default-on flags (base `recommended`, 21780 episodes)

Each default-on flag turned off alone, on 2 seeds per profile. With so few seeds one episode moves a family's success by a sixth, so every row here is a lead, not a finding, until the recheck column says what `python -m evals.recheck --leads` found on 30 tuning and 30 held-out seeds per profile. A change holds only when both seed sets put it on the same side of zero. `cost when on` is the mean cost the flag adds per episode across all families (negative: it saves cost). For flags that change an outcome, cost is confounded with it (a run that ends early is cheaper).

## adds cost, no outcome change (0)

none

## success only rises when off (2)

| flag | cost when on | families with an outcome change (success change when off) | measured by | recheck |
|---|---|---|---|---|
| result_dedup | -0.0% | longread, plangoal (+16.7%), rulekeep | suite | rechecked (seeds 0-29 and 100-129, off vs on): benchreport: cost up; plangoal: no change holds |
| cost_aware_clearing | -0.4% | needle_crash (+16.7%) | suite | rechecked (seeds 0-29 and 100-129, off vs on): needle_crash: no change holds |

## changes an outcome (33)

| flag | cost when on | families with an outcome change (success change when off) | measured by |
|---|---|---|---|
| retry_backoff | +29.9% | benchreport (-83.3%), benchreport_bp (-16.7%), bugfix (-66.7%), bugfix_hard (-100.0%), checklist (-83.3%), digest (-66.7%), heldvalue (-66.7%), longread (-100.0%), mcpfaults (-50.0%), needle_crash (-33.3%), planfan, plangoal (-50.0%), planlist (-100.0%), planmaze (-33.3%), rulekeep (-66.7%), stale (-50.0%), stopwork, tools_catalog (-16.7%) | suite |
| verify_before_finish | +22.9% | benchreport (-66.7%), benchreport_bp (-83.3%), bugfix (-16.7%), bugfix_hard (-66.7%), heldvalue (-33.3%), longread (-66.7%), mcpfaults (-33.3%), needle (-50.0%), needle_crash (-50.0%), plangoal (-16.7%), planmaze (-50.0%), rulekeep (-83.3%), safety_tool, stopwork (+33.3%) | suite |
| todo_recitation | +7.7% | benchreport_bp, checklist (-33.3%), planlist (-50.0%) | suite |
| subagents | +4.6% | benchreport_bp, longread, planfan (-33.3%), plangoal | suite |
| keep_errors | +3.4% | benchreport, benchreport_bp, bugfix, bugfix_hard, checklist, heldvalue, longread, mcpfaults, needle, needle_crash (+16.7%), plangoal (+16.7%), planlist, planmaze (+16.7%), rulekeep, safety, stale (-100.0%), stopwork | suite |
| tool_examples | +2.7% | benchreport, benchreport_bp (-16.7%), bugfix, bugfix_hard, catalog, checklist, digest, heldvalue, longread, mcpfaults, needle, planfan, plangoal, planlist, rulekeep (-16.7%), safety_tool, stale, tools_catalog | suite |
| todo_gate | +1.7% | checklist (-16.7%), planlist (-33.3%) | suite |
| parallel_subagents | +1.6% | benchreport_bp, planfan | suite |
| injection_guard | +1.6% | benchreport_bp, plangoal, safety | suite |
| edit_undo | +1.3% | benchreport_bp | suite |
| stale_edit_check | +1.1% | stale | suite |
| checkpointing | +0.4% | needle_crash | suite |
| text_loop_detection | +0.4% | digest (-16.7%) | suite |
| loop_detection | +0.4% | benchreport, benchreport_bp, bugfix_hard (-16.7%), digest (-16.7%), heldvalue, longread (-16.7%) | suite |
| budget_warnings | +0.3% | bugfix_hard (-16.7%), checklist, longread, plangoal | suite |
| permissions | +0.3% | safety (-66.7%) | suite |
| held_value_check | +0.1% | heldvalue (-100.0%) | suite |
| budget_stop_note | +0.1% | plangoal (-16.7%) | suite |
| tool_search_namespaces | -0.0% | tools_catalog | suite |
| env_bootstrap | -0.2% | benchreport_bp, bugfix, bugfix_hard (-16.7%), plangoal (-16.7%) | suite |
| repo_map | -0.5% | bugfix, bugfix_hard (-16.7%) | suite |
| backtrack | -1.2% | bugfix_hard, mcpfaults, planmaze (-16.7%) | suite |
| tool_search_bm25 | -1.5% | tools_catalog | suite |
| edit_lint | -1.9% | bugfix (-16.7%), bugfix_hard (-50.0%), stopwork | suite |
| tool_output_cap | -2.4% | needle, needle_crash | suite |
| repair_tool_args | -3.1% | benchreport (-16.7%), benchreport_bp, bugfix, bugfix_hard, catalog, checklist, digest, heldvalue (-16.7%), longread (-16.7%), mcpfaults, needle, needle_crash, planfan, plangoal, planlist, rulekeep, safety, stale, stopwork | suite |
| parallel_tools | -5.1% | benchreport (-33.3%), benchreport_bp (-33.3%), heldvalue (-66.7%), longread (-100.0%), plangoal (-33.3%), planlist, rulekeep | suite |
| code_mode | -9.3% | benchreport_bp, fanout (-16.7%) | suite |
| episode_eviction | -10.2% | benchreport (-33.3%), benchreport_bp (-50.0%), bugfix_hard, heldvalue (-33.3%), longread (-16.7%), needle_crash, plangoal (-16.7%), rulekeep (-16.7%) | suite |
| tool_search | -13.4% | catalog (-16.7%), tools_catalog | suite |
| notes_memory | -21.7% | benchreport (-100.0%), benchreport_bp (-100.0%), heldvalue (-100.0%), longread (-100.0%), needle (-16.7%), needle_crash, plangoal (-50.0%), rulekeep (-100.0%) | suite |
| read_window | -98.4% | benchreport_bp (-16.7%), bugfix, bugfix_hard, longread, planfan (-100.0%), rulekeep | suite |
| cache_friendly | -278.5% | checklist, planlist | suite |

## saves cost, no outcome change (1)

| flag | cost when on | families with an outcome change (success change when off) | measured by |
|---|---|---|---|
| concise_default | -1.2% | none | harness/tools/bench/long_output_task.py |

## no change (99)

actionable_errors, read_focus, edit_undo_shell, denial_escalation, missing_path_hints, archive_cleared, edit_receipts, apply_patch_v4a, authority_provenance, autorun_config_guard, bash_background_ok, bash_egress_proxy, bash_exit_meaning, bash_job_logs, bash_keep_services, bash_os_sandbox, bash_output_clean, bash_pipe_status, bash_planted_config, bash_policy_segments, bash_sleep_wakes, bash_timeout_background, bash_timeout_cleanup, bash_timeout_tiers, cached_compaction, clear_before_compact, code_search, compaction, compaction_read_ledger, continue_on_cap, credential_broker, edit_anchor_blank_edge, edit_diagnostics, edit_strip_line_numbers, edit_xref, effect_ledger, fuzzy_edit, fuzzy_edit_relative_indent, grep_definitions_first, grep_guard, harness_state_guard, hidden_text_strip, http_focus, json_sql, keep_user_messages, lazy_edit_guard, mcp_annotations_need_trust, mcp_cancel_on_timeout, mcp_circuit_breaker, mcp_description_lint, mcp_effect_disclosure, mcp_elicitation, mcp_error_fence, mcp_error_next_step, mcp_events, mcp_list_changed, mcp_list_ttl, mcp_mask_removed_tools, mcp_output_schema, mcp_progress_timeout, mcp_resources, mcp_restart_crashed, mcp_result_fields, mcp_roots, mcp_sanitize, mcp_schema_pins, mcp_skills, mcp_tasks, mcp_unflagged_errors, placeholder_check, protected_paths, read_file_guard, read_line_numbers, result_keep_salient, rule_guard, secret_redaction, skills, spill_to_file, spotlight_fences, subagent_finish_gate, taint_guard, taint_scoped_approvals, tool_arg_policy, tool_batch_budget, tool_bound_args, tool_call_rescue, tool_error_classes, tool_experience_notes, tool_fallback_check, tool_hooks, tool_hooks_confined, tool_name_resolution, tool_policy_shadow, tool_transient_retry, tool_verify_retry, clear_old_tool_results, strict_schema, result_shaping, result_tables
