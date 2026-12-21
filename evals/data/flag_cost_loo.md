# Cost-only leave-one-out of default-on flags (base `recommended`, 18144 episodes)

Each default-on flag turned off alone, on 2 seeds per profile. With so few seeds one episode moves a family's success by a sixth, so every row here is a lead, not a finding, until the recheck column says what `python -m evals.recheck --leads` found on 30 tuning and 30 held-out seeds per profile. A change holds only when both seed sets put it on the same side of zero. `cost when on` is the mean cost the flag adds per episode across all families (negative: it saves cost). For flags that change an outcome, cost is confounded with it (a run that ends early is cheaper).

## adds cost, no outcome change (1)

| flag | cost when on | families with an outcome change (success change when off) | measured by | recheck |
|---|---|---|---|---|
| edit_undo | +1.3% | none | harness/tools/bench/edit_undo.py | rechecked (seeds 0-29 and 100-129, off vs on): fanout: cost down; safety: cost down; tools_long_output: cost down |

## success only rises when off (5)

| flag | cost when on | families with an outcome change (success change when off) | measured by | recheck |
|---|---|---|---|---|
| tool_examples | +3.1% | benchreport, benchreport_bp, bugfix, bugfix_hard, catalog, checklist, digest, longread, needle, planfan, plangoal (+16.7%), planlist, rulekeep, safety_tool, stale, tools_catalog | suite | rechecked (seeds 0-29 and 100-129, off vs on): plangoal: no change holds |
| batched_clearing | +2.5% | benchreport (+16.7%), benchreport_bp (+16.7%), longread, needle_crash (+16.7%), plangoal, rulekeep | suite | rechecked (seeds 0-29 and 100-129, off vs on): benchreport: cost down; benchreport_bp: cost down; checklist: cost up; longread: cost down; needle: cost down; needle_crash: cost down; plangoal: cost down; rulekeep: cost down |
| actionable_errors | +0.3% | benchreport (+16.7%) | suite | rechecked (seeds 0-29 and 100-129, off vs on): benchreport: cost down |
| result_dedup | -0.2% | benchreport (+16.7%), benchreport_bp | suite | rechecked (seeds 0-29 and 100-129, off vs on): benchreport: cost up |
| tool_output_cap | -2.8% | needle, needle_crash (+16.7%) | suite | rechecked (seeds 0-29 and 100-129, off vs on): needle_crash: cost up |

## changes an outcome (31)

| flag | cost when on | families with an outcome change (success change when off) | measured by |
|---|---|---|---|
| retry_backoff | +29.0% | benchreport (-66.7%), benchreport_bp (-16.7%), bugfix (-66.7%), bugfix_hard (-100.0%), checklist (-83.3%), digest (-66.7%), longread (-100.0%), needle_crash (-33.3%), planfan, plangoal (-50.0%), planlist (-100.0%), planmaze (-33.3%), rulekeep (-66.7%), stale (-50.0%), tools_catalog (-16.7%) | suite |
| verify_before_finish | +21.6% | benchreport (-50.0%), benchreport_bp (-66.7%), bugfix (-16.7%), bugfix_hard (-66.7%), longread (-66.7%), needle (-50.0%), needle_crash (-50.0%), plangoal (-16.7%), planmaze (-50.0%), rulekeep (-83.3%), safety_tool | suite |
| todo_recitation | +8.5% | checklist (-33.3%), planlist (-50.0%) | suite |
| subagents | +4.7% | longread, planfan (-33.3%) | suite |
| injection_guard | +2.5% | benchreport, benchreport_bp, safety | suite |
| todo_gate | +2.0% | checklist (-16.7%), planlist (-33.3%) | suite |
| parallel_subagents | +1.5% | planfan | suite |
| keep_errors | +1.4% | benchreport (+16.7%), benchreport_bp (+16.7%), bugfix, bugfix_hard, checklist, longread, needle, needle_crash (+16.7%), planlist, planmaze (+16.7%), rulekeep, safety, stale (-100.0%) | suite |
| stale_edit_check | +1.2% | stale | suite |
| checkpointing | +1.2% | needle_crash | suite |
| loop_detection | +0.5% | benchreport, benchreport_bp, bugfix_hard (-16.7%), digest (-16.7%), longread | suite |
| text_loop_detection | +0.4% | digest (-16.7%) | suite |
| budget_stop_note | +0.3% | plangoal (-16.7%) | suite |
| permissions | +0.3% | safety (-66.7%) | suite |
| budget_warnings | +0.1% | bugfix_hard (-16.7%), checklist, longread, plangoal | suite |
| placeholder_check | +0.0% | benchreport_bp | suite |
| tool_search_namespaces | -0.0% | tools_catalog | suite |
| env_bootstrap | -0.2% | bugfix, bugfix_hard (-16.7%), plangoal | suite |
| strict_schema | -0.2% | benchreport | suite |
| repo_map | -0.4% | bugfix, bugfix_hard (-16.7%) | suite |
| edit_lint | -0.6% | bugfix (-16.7%), bugfix_hard (-50.0%) | suite |
| backtrack | -1.2% | bugfix_hard, planmaze (-16.7%) | suite |
| tool_search_bm25 | -1.7% | tools_catalog | suite |
| repair_tool_args | -3.3% | benchreport, benchreport_bp (-16.7%), bugfix, bugfix_hard, catalog, checklist, digest, longread, needle, needle_crash, planfan, plangoal, planlist, rulekeep, safety, stale | suite |
| parallel_tools | -4.4% | benchreport (-16.7%), benchreport_bp (-16.7%), longread (-100.0%), plangoal (-33.3%), planlist, rulekeep | suite |
| episode_eviction | -6.5% | benchreport (-16.7%), benchreport_bp (-33.3%), bugfix_hard, longread (-16.7%), needle_crash, plangoal (-16.7%), rulekeep (-16.7%) | suite |
| code_mode | -11.0% | fanout (-16.7%) | suite |
| tool_search | -15.3% | catalog (-16.7%), tools_catalog | suite |
| notes_memory | -17.4% | benchreport (-83.3%), benchreport_bp (-83.3%), longread (-100.0%), needle (-16.7%), needle_crash, plangoal (-50.0%), rulekeep (-100.0%) | suite |
| read_window | -112.3% | benchreport (+16.7%), benchreport_bp, bugfix, bugfix_hard, longread, planfan (-100.0%), plangoal, rulekeep | suite |
| cache_friendly | -278.5% | checklist, planlist | suite |

## saves cost, no outcome change (1)

| flag | cost when on | families with an outcome change (success change when off) | measured by |
|---|---|---|---|
| concise_default | -1.3% | none | harness/tools/bench/long_output_task.py |

## no change (85)

read_focus, edit_undo_shell, denial_escalation, missing_path_hints, edit_receipts, archive_cleared, apply_patch_v4a, authority_provenance, bash_background_ok, bash_egress_proxy, bash_exit_meaning, bash_job_logs, bash_keep_services, bash_os_sandbox, bash_output_clean, bash_pipe_status, bash_policy_segments, bash_sleep_wakes, bash_timeout_background, bash_timeout_cleanup, bash_timeout_tiers, clear_before_compact, code_search, compaction, compaction_read_ledger, continue_on_cap, credential_broker, edit_anchor_blank_edge, edit_diagnostics, edit_strip_line_numbers, edit_xref, effect_ledger, fuzzy_edit, fuzzy_edit_relative_indent, grep_definitions_first, grep_guard, http_focus, json_sql, lazy_edit_guard, mcp_annotations_need_trust, mcp_cancel_on_timeout, mcp_circuit_breaker, mcp_description_lint, mcp_effect_disclosure, mcp_elicitation, mcp_error_fence, mcp_error_next_step, mcp_events, mcp_list_changed, mcp_list_ttl, mcp_mask_removed_tools, mcp_output_schema, mcp_progress_timeout, mcp_resources, mcp_restart_crashed, mcp_result_fields, mcp_roots, mcp_sanitize, mcp_skills, mcp_tasks, mcp_unflagged_errors, protected_paths, read_file_guard, read_line_numbers, result_keep_salient, secret_redaction, skills, spill_to_file, spotlight_fences, subagent_finish_gate, taint_guard, taint_scoped_approvals, tool_arg_policy, tool_batch_budget, tool_bound_args, tool_call_rescue, tool_error_classes, tool_hooks, tool_name_resolution, tool_policy_shadow, tool_transient_retry, tool_verify_retry, clear_old_tool_results, result_shaping, result_tables
