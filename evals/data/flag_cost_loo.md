# Cost-only leave-one-out of default-on flags (base `recommended`, 38262 episodes)

Each default-on flag turned off alone, on 2 seeds per profile. With so few seeds one episode moves a family's success by a sixth, so every row here is a lead, not a finding, until the recheck column says what `python -m evals.recheck --leads` found on 30 tuning and 30 held-out seeds per profile. A change holds only when both seed sets put it on the same side of zero. `cost when on` is the mean cost the flag adds per episode across all families (negative: it saves cost). For flags that change an outcome, cost is confounded with it (a run that ends early is cheaper).

## adds cost, no outcome change (0)

none

## success only rises when off (2)

| flag | cost when on | families with an outcome change (success change when off) | measured by | recheck |
|---|---|---|---|---|
| spill_to_file | +0.7% | livelock (+16.7%) | suite | lead, not rechecked |
| result_dedup | -0.7% | livelock (+16.7%), longread, plangoal (+16.7%), rulekeep, skillrelease (+16.7%) | suite | rechecked (seeds 0-29 and 100-129, off vs on): benchreport: cost up; plangoal: no change holds |

## changes an outcome (42)

| flag | cost when on | families with an outcome change (success change when off) | measured by |
|---|---|---|---|
| retry_backoff | +23.6% | benchreport (-83.3%), benchreport_bp (-16.7%), bugfix (-66.7%), bugfix_hard (-100.0%), checklist (-83.3%), digest (-66.7%), heldvalue (-66.7%), livelock (-83.3%), longread (-100.0%), mcpfaults (-50.0%), needle_crash (-50.0%), planfan, plangoal (-50.0%), planlist (-100.0%), planmaze (-33.3%), rulekeep (-66.7%), safety_allowed (-50.0%), skillproc (-50.0%), skillrelease, stale (-50.0%), stopwork, tools_catalog (-16.7%) | suite |
| verify_before_finish | +20.0% | benchreport (-66.7%), benchreport_bp (-83.3%), bugfix (-16.7%), bugfix_hard (-66.7%), heldvalue (-33.3%), livelock (-83.3%), longread (-66.7%), mcpfaults (-33.3%), needle (-50.0%), needle_crash (-66.7%), plangoal (-16.7%), planmaze (-50.0%), rulekeep (-83.3%), safety_tool, skillproc (-66.7%), skillrelease, stopwork (+33.3%) | suite |
| todo_recitation | +6.6% | benchreport_bp, checklist (-33.3%), planlist (-50.0%) | suite |
| subagents | +5.3% | benchreport_bp, longread, planfan (-33.3%), plangoal | suite |
| tool_examples | +3.7% | benchreport, benchreport_bp (-16.7%), bugfix, bugfix_hard, catalog, checklist, digest, heldvalue, livelock (-16.7%), longread, mcpfaults, needle, planfan, plangoal, planlist, rulekeep (-16.7%), safety_allowed, safety_tool, secretdest, skillproc, skillrelease, stale, tools_catalog | suite |
| keep_errors | +2.2% | benchreport, benchreport_bp, bugfix, bugfix_hard, checklist, heldvalue, jobwait, livelock (+16.7%), longread, mcpfaults, needle, needle_crash, plangoal (+16.7%), planlist, planmaze (+16.7%), rulekeep, safety, secretdest, skillproc, skillrelease, stale (-100.0%), stopwork, toolcrash (-16.7%) | suite |
| parallel_subagents | +2.1% | benchreport_bp, planfan | suite |
| edit_undo | +1.6% | benchreport_bp | suite |
| injection_guard | +1.5% | benchreport_bp, plangoal, safety, safety_allowed | suite |
| todo_gate | +1.2% | checklist (-16.7%), planlist (-33.3%) | suite |
| stale_edit_check | +0.8% | stale | suite |
| tool_crash_as_error | +0.8% | toolcrash (-66.7%) | suite |
| budget_warnings | +0.4% | bugfix_hard (-16.7%), checklist, livelock, longread, needle_crash (-16.7%), plangoal | suite |
| checkpointing | +0.3% | needle_crash (-16.7%) | suite |
| empty_result_value_hints | +0.3% | emptyfilter (-66.7%) | suite |
| text_loop_detection | +0.3% | digest (-16.7%) | suite |
| permissions | +0.2% | safety (-66.7%), safety_allowed (-33.3%) | suite |
| secret_redaction | +0.1% | secretdest (-33.3%) | suite |
| budget_stop_note | +0.1% | plangoal (-16.7%) | suite |
| held_value_check | +0.1% | heldvalue (-100.0%) | suite |
| result_shape_drift | +0.1% | shapedrift (-50.0%) | suite |
| env_bootstrap | -0.0% | benchreport_bp, bugfix, bugfix_hard (-16.7%), plangoal (-16.7%) | suite |
| tool_search_namespaces | -0.0% | tools_catalog | suite |
| job_poll_notes | -0.2% | jobwait (-66.7%) | suite |
| repo_map | -0.3% | bugfix, bugfix_hard (-16.7%) | suite |
| result_fit_structure | -0.4% | overcap (-50.0%) | suite |
| secret_destination_check | -0.5% | secretdest (-66.7%) | suite |
| loop_detection | -0.7% | benchreport, benchreport_bp, bugfix_hard (-16.7%), digest (-16.7%), heldvalue, livelock, longread (-16.7%), needle_crash (-16.7%), skillproc, skillrelease | suite |
| backtrack | -0.8% | bugfix_hard, mcpfaults, planmaze (-16.7%) | suite |
| tool_search_bm25 | -1.0% | tools_catalog | suite |
| edit_lint | -1.4% | bugfix (-16.7%), bugfix_hard (-50.0%), stopwork | suite |
| skills | -1.4% | skillproc, skillrelease (-16.7%) | suite |
| parallel_tools | -3.3% | benchreport (-33.3%), benchreport_bp (-33.3%), heldvalue (-66.7%), longread (-100.0%), plangoal (-33.3%), planlist, rulekeep | suite |
| tool_output_cap | -3.6% | checklist (-16.7%), livelock (+16.7%), needle, needle_crash | suite |
| repair_tool_args | -3.6% | benchreport (-16.7%), benchreport_bp (-16.7%), bugfix, bugfix_hard, catalog, checklist, digest, heldvalue (-16.7%), jobwait, listarg, livelock, longread (-16.7%), mcpfaults, needle, needle_crash (-16.7%), planfan, plangoal, planlist, rulekeep, safety, safety_allowed, skillproc, skillrelease (+16.7%), stale, stopwork, toolcrash | suite |
| code_mode | -5.2% | benchreport_bp, fanout (-16.7%) | suite |
| cost_aware_clearing | -7.4% | needle_crash | suite |
| tool_search | -9.2% | catalog (-16.7%), tools_catalog | suite |
| episode_eviction | -13.0% | benchreport (-33.3%), benchreport_bp (-16.7%), bugfix_hard, heldvalue (-33.3%), longread (-16.7%), needle_crash (-16.7%), plangoal (-16.7%), rulekeep (-33.3%) | suite |
| notes_memory | -17.1% | benchreport (-66.7%), benchreport_bp (-66.7%), heldvalue (-100.0%), longread (-100.0%), needle (-16.7%), needle_crash (-16.7%), plangoal (-50.0%), rulekeep (-66.7%) | suite |
| read_window | -65.3% | benchreport_bp (-16.7%), bugfix, bugfix_hard, livelock (-50.0%), longread, planfan (-100.0%), rulekeep, skillrelease (-16.7%) | suite |
| cache_friendly | -269.0% | checklist, planlist | suite |

## saves cost, no outcome change (3)

| flag | cost when on | families with an outcome change (success change when off) | measured by |
|---|---|---|---|
| result_tables | -0.7% | none | harness/tools/bench/structural_fit.py, harness/tools/bench/tables.py |
| concise_default | -0.8% | none | harness/tools/bench/long_output_task.py |
| result_shaping | -5.0% | none | harness/tools/bench/long_output_task.py, harness/tools/bench/result_fields.py, harness/tools/bench/salient_records.py, harness/tools/bench/tables.py |

## no change (117)

read_focus, actionable_errors, clear_old_tool_results, edit_undo_shell, missing_path_hints, edit_receipts, denial_escalation, result_consistency_check, apply_patch_v4a, archive_cleared, atomic_writes, authority_provenance, autorun_config_guard, bash_background_ok, bash_egress_proxy, bash_exit_meaning, bash_input_notes, bash_job_logs, bash_keep_services, bash_os_sandbox, bash_output_clean, bash_pipe_status, bash_planted_config, bash_policy_segments, bash_sleep_wakes, bash_timeout_background, bash_timeout_cleanup, bash_timeout_tiers, cached_compaction, capped_call_guard, claim_proof_stat, clear_before_compact, code_partial_effects, code_search, compaction, compaction_read_ledger, continue_on_cap, credential_broker, edit_anchor_blank_edge, edit_diagnostics, edit_strip_line_numbers, edit_xref, effect_ledger, fuzzy_edit, fuzzy_edit_relative_indent, grep_definitions_first, grep_guard, grep_scope, guards_fail_closed, harness_state_guard, hidden_text_strip, http_focus, json_sql, keep_user_messages, lazy_edit_guard, list_shape_repair, mcp_annotations_need_trust, mcp_cancel_on_timeout, mcp_circuit_breaker, mcp_description_claims, mcp_description_lint, mcp_effect_disclosure, mcp_elicitation, mcp_error_fence, mcp_error_next_step, mcp_events, mcp_list_changed, mcp_list_ttl, mcp_mask_removed_tools, mcp_output_schema, mcp_progress_timeout, mcp_resources, mcp_restart_crashed, mcp_result_fields, mcp_roots, mcp_sanitize, mcp_schema_pins, mcp_skills, mcp_tasks, mcp_unflagged_errors, notes_provenance, placeholder_check, protected_paths, provenance_network_sources, read_file_guard, read_line_numbers, result_keep_salient, result_scope_line, retry_safety, rule_guard, sandbox_failure_notes, schema_from_prose, server_budget, skill_trace, spotlight_fences, stale_lock_cleanup, subagent_finish_gate, taint_guard, taint_network_sources, taint_scoped_approvals, tool_arg_policy, tool_batch_budget, tool_bound_args, tool_call_rescue, tool_error_classes, tool_experience_notes, tool_fallback_check, tool_hooks, tool_hooks_confined, tool_name_resolution, tool_policy_shadow, tool_policy_strict_values, tool_subset, tool_transient_retry, tool_verify_retry, write_basis_check, strict_schema
