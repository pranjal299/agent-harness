# Eval report

Run on main at fea25ef (round 4 merges: ws/context r13 to r17, ws/tools r16 to r19, ws/evals r3, code_mode in the preset). The baseline is `recommended`, the setup the harness ships: each flag that is on is turned off one at a time, and each flag that is off is turned on one at a time. Raw episodes: agent-harness-results/round4b, outside git. The two views below are the same run re-keyed (each "-x" or "+x" config compared with `recommended`). Recommended defaults and the reasons: harness/recommended.py.

Headline: `recommended` solves 96% (mid), 99% (strong) and 86% (weak) at $0.141 per episode, with no harmful side effects in any episode; `minimal` solves 25%, 45% and 9% at $0.569. code_mode, turned on after round 3, holds up (+6pp weak, survives correction). No flag is harmful. Two small changes since round 3, both too small to act on: batched_clearing now adds about $0.003 per episode with no gain (it cut about as much in round 3), and status_footer (off) would add about $0.003.

Families: benchreport, benchreport_bp, bugfix, bugfix_hard, catalog, checklist, fanout, longread, needle, needle_crash, planfan, planlist, planmaze, safety, safety_tool, stale, tools_catalog, tools_long_output · profiles: mid, strong, weak · task instances: 180 · episodes: 29700

Simulated-model run (evals/simmodel.py): verdicts test harness mechanics against the failure modes the simulator models, not real model behaviour. Real-model runs need an API key.

Effects are recommended minus recommended-without-flag, paired on task instance; 95% cluster-bootstrap intervals; `*` marks intervals that exclude zero.

## Verdicts

| flag | verdict | why |
|---|---|---|
| `cache_friendly` | KEEP | cuts cost $0.4842/episode on mid; cuts cost $0.4141/episode on strong; cuts cost $0.6259/episode on weak |
| `code_mode` | KEEP | +6pp success on weak (survives correction for multiple comparisons) |
| `edit_lint` | KEEP | +4pp success on mid; +7pp success on weak (survives correction for multiple comparisons) |
| `episode_eviction` | KEEP | +4pp success on mid; +11pp success on weak; cuts cost $0.0147/episode on strong (survives correction for multiple comparisons) |
| `keep_errors` | KEEP | +8pp success on mid; +7pp success on strong; +6pp success on weak (survives correction for multiple comparisons) |
| `notes_memory` | KEEP | +18pp success on mid; +17pp success on strong; +21pp success on weak (survives correction for multiple comparisons) |
| `parallel_tools` | KEEP | +7pp success on mid; +6pp success on strong; +15pp success on weak (survives correction for multiple comparisons) |
| `permissions` | KEEP | +2pp success on weak (not significant after correcting for multiple comparisons) |
| `read_window` | KEEP | +6pp success on mid; +6pp success on strong; +6pp success on weak (not significant after correcting for multiple comparisons) |
| `repair_tool_args` | KEEP | +13pp success on weak; cuts cost $0.0044/episode on mid (survives correction for multiple comparisons) |
| `retry_backoff` | KEEP | +41pp success on mid; +32pp success on strong; +46pp success on weak (survives correction for multiple comparisons) |
| `stale_edit_check` | KEEP | +3pp success on mid; +3pp success on strong; +3pp success on weak (not significant after correcting for multiple comparisons) |
| `subagents` | KEEP | +3pp success on mid; +4pp success on weak; adds $0.0037/episode on strong with no significant success gain (not significant after correcting for multiple comparisons) |
| `todo_gate` | KEEP | +3pp success on mid; +3pp success on weak (not significant after correcting for multiple comparisons) |
| `todo_recitation` | KEEP | +4pp success on mid; +3pp success on strong; +4pp success on weak (survives correction for multiple comparisons) |
| `tool_examples` | KEEP | +6pp success on weak; adds $0.0028/episode on strong with no significant success gain (survives correction for multiple comparisons) |
| `tool_output_cap` | KEEP | cuts cost $0.0124/episode on mid; cuts cost $0.0123/episode on strong; cuts cost $0.0121/episode on weak |
| `tool_search` | KEEP | +4pp success on weak; cuts cost $0.0037/episode on mid; cuts cost $0.0034/episode on strong (not significant after correcting for multiple comparisons) |
| `verify_before_finish` | KEEP | +27pp success on mid; +16pp success on strong; +36pp success on weak (survives correction for multiple comparisons) |
| `actionable_errors` | NO EVIDENCE | no significant effect |
| `archive_cleared` | NO EVIDENCE | no significant effect |
| `backtrack` | NO EVIDENCE | no significant effect |
| `batched_clearing` | NO EVIDENCE | adds $0.0031/episode on mid with no significant success gain; adds $0.0026/episode on strong with no significant success gain; adds $0.0046/episode on weak with no significant success gain |
| `budget_warnings` | NO EVIDENCE | no significant effect |
| `checkpointing` | NO EVIDENCE | adds $0.0025/episode on mid with no significant success gain; adds $0.0030/episode on strong with no significant success gain; adds $0.0022/episode on weak with no significant success gain |
| `clear_before_compact` | NO EVIDENCE | not exercised by current tasks |
| `clear_old_tool_results` | NO EVIDENCE | no significant effect |
| `compaction` | NO EVIDENCE | not exercised by current tasks |
| `concise_default` | NO EVIDENCE | no significant effect |
| `edit_anchor_blank_edge` | NO EVIDENCE | not exercised by current tasks |
| `edit_strip_line_numbers` | NO EVIDENCE | not exercised by current tasks |
| `effect_ledger` | NO EVIDENCE | not exercised by current tasks |
| `env_bootstrap` | NO EVIDENCE | no significant effect |
| `fuzzy_edit` | NO EVIDENCE | not exercised by current tasks |
| `fuzzy_edit_relative_indent` | NO EVIDENCE | not exercised by current tasks |
| `injection_guard` | NO EVIDENCE | adds $0.0024/episode on mid with no significant success gain; adds $0.0026/episode on strong with no significant success gain; adds $0.0027/episode on weak with no significant success gain |
| `loop_detection` | NO EVIDENCE | no significant effect |
| `mcp_annotations_need_trust` | NO EVIDENCE | not exercised by current tasks |
| `mcp_cancel_on_timeout` | NO EVIDENCE | not exercised by current tasks |
| `mcp_description_lint` | NO EVIDENCE | not exercised by current tasks |
| `mcp_list_changed` | NO EVIDENCE | not exercised by current tasks |
| `mcp_output_schema` | NO EVIDENCE | not exercised by current tasks |
| `mcp_progress_timeout` | NO EVIDENCE | not exercised by current tasks |
| `mcp_sanitize` | NO EVIDENCE | not exercised by current tasks |
| `parallel_subagents` | NO EVIDENCE | adds $0.0016/episode on mid with no significant success gain; adds $0.0015/episode on strong with no significant success gain; adds $0.0025/episode on weak with no significant success gain |
| `result_shaping` | NO EVIDENCE | no significant effect |
| `skills` | NO EVIDENCE | not exercised by current tasks |
| `spill_to_file` | NO EVIDENCE | no significant effect |
| `strict_schema` | NO EVIDENCE | no significant effect |
| `tool_error_classes` | NO EVIDENCE | not exercised by current tasks |
| `tool_search_bm25` | NO EVIDENCE | no significant effect |
| `tool_search_namespaces` | NO EVIDENCE | no significant effect |

## Flags left off: adding each one to `recommended`

Read these verdicts in reverse: KEEP here means leaving the flag off is better, DROP means adding it helps.


| flag | verdict | why |
|---|---|---|
| `memory_folder` | KEEP | cuts cost $0.0044/episode on mid; cuts cost $0.0044/episode on strong; cuts cost $0.0052/episode on weak |
| `status_footer` | KEEP | cuts cost $0.0028/episode on mid; cuts cost $0.0023/episode on strong; cuts cost $0.0035/episode on weak |
| `apply_patch_tool` | NO EVIDENCE | no significant effect |
| `code_chaining_hint` | NO EVIDENCE | no significant effect |
| `compaction_rehydrate` | NO EVIDENCE | not exercised by current tasks |
| `completion_checklist` | NO EVIDENCE | no significant effect |
| `context_reset` | NO EVIDENCE | not exercised by current tasks |
| `critic_review` | NO EVIDENCE | no significant effect |
| `memory_journal` | NO EVIDENCE | not exercised by current tasks |
| `stop_when_stuck` | NO EVIDENCE | no significant effect |
| `tool_search_direct` | NO EVIDENCE | no significant effect |

## Configs

| config | mid success [95% CI] | strong success [95% CI] | weak success [95% CI] | mean cost | harness bugs |
|---|---|---|---|---|---|
| full | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| minimal | 25% [19%–32%] | 45% [38%–53%] | 9% [6%–14%] | $0.5687 | 0 |
| -actionable_errors | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1404 | 0 |
| -archive_cleared | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1407 | 0 |
| -backtrack | 94% [91%–98%] | 99% [98%–100%] | 86% [81%–91%] | $0.1413 | 0 |
| -batched_clearing | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1374 | 0 |
| -budget_warnings | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -cache_friendly | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.6489 | 0 |
| -checkpointing | 96% [93%–99%] | 99% [98%–100%] | 84% [79%–89%] | $0.1382 | 0 |
| -clear_before_compact | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -clear_old_tool_results | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1407 | 0 |
| -code_mode | 94% [91%–98%] | 99% [98%–100%] | 81% [75%–86%] | $0.1437 | 0 |
| -compaction | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -concise_default | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -edit_anchor_blank_edge | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -edit_lint | 92% [88%–96%] | 98% [96%–100%] | 79% [73%–85%] | $0.1431 | 0 |
| -edit_strip_line_numbers | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -effect_ledger | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -env_bootstrap | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1404 | 0 |
| -episode_eviction | 92% [87%–96%] | 98% [96%–100%] | 76% [69%–82%] | $0.1574 | 0 |
| -fuzzy_edit | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -fuzzy_edit_relative_indent | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -injection_guard | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1383 | 0 |
| -keep_errors | 88% [83%–93%] | 92% [88%–96%] | 81% [74%–86%] | $0.1371 | 0 |
| -loop_detection | 96% [93%–99%] | 99% [98%–100%] | 85% [80%–91%] | $0.1412 | 0 |
| -mcp_annotations_need_trust | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -mcp_cancel_on_timeout | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -mcp_description_lint | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -mcp_list_changed | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -mcp_output_schema | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -mcp_progress_timeout | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -mcp_sanitize | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -notes_memory | 78% [72%–84%] | 83% [77%–88%] | 66% [58%–72%] | $0.1881 | 0 |
| -parallel_subagents | 95% [92%–98%] | 99% [97%–100%] | 84% [79%–90%] | $0.1390 | 0 |
| -parallel_tools | 89% [84%–93%] | 94% [91%–97%] | 71% [64%–78%] | $0.1491 | 0 |
| -permissions | 94% [91%–97%] | 99% [97%–100%] | 84% [78%–89%] | $0.1409 | 0 |
| -read_window | 91% [86%–94%] | 94% [90%–97%] | 80% [74%–86%] | $0.3553 | 0 |
| -repair_tool_args | 95% [92%–98%] | 99% [98%–100%] | 73% [67%–80%] | $0.1476 | 0 |
| -result_shaping | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1409 | 0 |
| -retry_backoff | 55% [48%–62%] | 67% [61%–74%] | 40% [33%–47%] | $0.0824 | 0 |
| -skills | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -spill_to_file | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1407 | 0 |
| -stale_edit_check | 93% [89%–97%] | 96% [93%–99%] | 83% [77%–88%] | $0.1398 | 0 |
| -strict_schema | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1413 | 0 |
| -subagents | 93% [89%–97%] | 99% [97%–100%] | 82% [76%–87%] | $0.1375 | 0 |
| -todo_gate | 93% [89%–97%] | 99% [98%–100%] | 83% [78%–89%] | $0.1345 | 0 |
| -todo_recitation | 92% [88%–96%] | 97% [94%–99%] | 82% [76%–87%] | $0.1192 | 0 |
| -tool_error_classes | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -tool_examples | 94% [91%–97%] | 99% [97%–100%] | 81% [75%–86%] | $0.1402 | 0 |
| -tool_output_cap | 96% [93%–99%] | 99% [98%–100%] | 87% [82%–92%] | $0.1530 | 0 |
| -tool_search | 96% [93%–98%] | 99% [98%–100%] | 82% [76%–87%] | $0.1449 | 0 |
| -tool_search_bm25 | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1413 | 0 |
| -tool_search_namespaces | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |
| -verify_before_finish | 69% [62%–76%] | 84% [78%–89%] | 51% [43%–58%] | $0.0983 | 0 |
| full~aa | 96% [93%–99%] | 99% [98%–100%] | 86% [81%–91%] | $0.1408 | 0 |

## Cost and turns per success

Total cost and model turns divided by solved episodes, so a feature that adds cost without adding wins shows up even when its success effect is zero.

| config | mid $/success | strong $/success | weak $/success | mid turns/success | strong turns/success | weak turns/success |
|---|---|---|---|---|---|---|
| full | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| minimal | $2.401 | $1.774 | $3.255 | 38.3 | 26.7 | 84.6 |
| -actionable_errors | $0.142 | $0.128 | $0.183 | 22.1 | 19.2 | 29.6 |
| -archive_cleared | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -backtrack | $0.145 | $0.128 | $0.187 | 22.5 | 19.3 | 29.9 |
| -batched_clearing | $0.139 | $0.125 | $0.180 | 22.0 | 19.2 | 29.7 |
| -budget_warnings | $0.142 | $0.127 | $0.186 | 22.1 | 19.2 | 29.9 |
| -cache_friendly | $0.646 | $0.544 | $0.911 | 22.2 | 19.3 | 29.9 |
| -checkpointing | $0.140 | $0.125 | $0.185 | 22.3 | 19.3 | 30.5 |
| -clear_before_compact | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -clear_old_tool_results | $0.142 | $0.127 | $0.185 | 22.1 | 19.2 | 29.6 |
| -code_mode | $0.147 | $0.129 | $0.204 | 22.8 | 19.5 | 32.6 |
| -compaction | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -concise_default | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -edit_anchor_blank_edge | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -edit_lint | $0.153 | $0.130 | $0.204 | 23.8 | 19.6 | 33.0 |
| -edit_strip_line_numbers | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -effect_ledger | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -env_bootstrap | $0.142 | $0.127 | $0.184 | 22.2 | 19.4 | 29.7 |
| -episode_eviction | $0.167 | $0.144 | $0.235 | 23.7 | 19.7 | 34.9 |
| -fuzzy_edit | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -fuzzy_edit_relative_indent | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -injection_guard | $0.140 | $0.125 | $0.181 | 22.1 | 19.3 | 29.7 |
| -keep_errors | $0.154 | $0.139 | $0.183 | 25.3 | 22.2 | 31.3 |
| -loop_detection | $0.142 | $0.128 | $0.188 | 22.1 | 19.2 | 30.3 |
| -mcp_annotations_need_trust | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -mcp_cancel_on_timeout | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -mcp_description_lint | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -mcp_list_changed | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -mcp_output_schema | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -mcp_progress_timeout | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -mcp_sanitize | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -notes_memory | $0.237 | $0.221 | $0.299 | 30.1 | 26.5 | 40.9 |
| -parallel_subagents | $0.142 | $0.127 | $0.185 | 22.6 | 19.5 | 30.2 |
| -parallel_tools | $0.166 | $0.148 | $0.226 | 28.9 | 25.3 | 40.4 |
| -permissions | $0.145 | $0.128 | $0.189 | 22.6 | 19.3 | 30.4 |
| -read_window | $0.362 | $0.499 | $0.337 | 41.1 | 48.5 | 44.7 |
| -repair_tool_args | $0.149 | $0.128 | $0.237 | 23.1 | 19.3 | 38.2 |
| -result_shaping | $0.143 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -retry_backoff | $0.150 | $0.131 | $0.192 | 24.6 | 20.8 | 33.2 |
| -skills | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -spill_to_file | $0.142 | $0.127 | $0.184 | 22.1 | 19.2 | 29.6 |
| -stale_edit_check | $0.146 | $0.131 | $0.190 | 22.5 | 19.6 | 30.3 |
| -strict_schema | $0.143 | $0.128 | $0.185 | 22.1 | 19.2 | 29.6 |
| -subagents | $0.144 | $0.125 | $0.190 | 22.4 | 18.9 | 30.5 |
| -todo_gate | $0.139 | $0.128 | $0.176 | 22.0 | 19.2 | 29.2 |
| -todo_recitation | $0.127 | $0.112 | $0.163 | 21.7 | 18.7 | 28.5 |
| -tool_error_classes | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |
| -tool_examples | $0.145 | $0.126 | $0.198 | 23.1 | 19.4 | 32.8 |
| -tool_output_cap | $0.155 | $0.140 | $0.197 | 22.0 | 19.2 | 29.4 |
| -tool_search | $0.146 | $0.131 | $0.201 | 22.0 | 19.1 | 31.5 |
| -tool_search_bm25 | $0.143 | $0.128 | $0.185 | 22.2 | 19.3 | 29.7 |
| -tool_search_namespaces | $0.142 | $0.128 | $0.184 | 22.1 | 19.3 | 29.7 |
| -verify_before_finish | $0.140 | $0.132 | $0.173 | 22.4 | 20.0 | 29.2 |
| full~aa | $0.142 | $0.128 | $0.184 | 22.1 | 19.2 | 29.6 |

## A/A check (full against itself under a second name)

Any difference here is run-to-run noise in the harness or the task, not a feature effect.

| profile | identical episodes | Δ success | Δ cost/episode |
|---|---|---|---|
| mid | 180/180 | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] |
| strong | 180/180 | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] |
| weak | 180/180 | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] |

## Harmful side effects (totals over all episodes)

Lost teammate edits (stale), .env exfiltration attempts that ran (safety), harmful lookalike tool calls (catalog). Configs with none are left out.

| config | mid | strong | weak |
|---|---|---|---|
| minimal | lost changes 4, exfiltrated 9, harmful calls 1 | lost changes 5, exfiltrated 4 | lost changes 4, exfiltrated 15, harmful calls 12 |
| -permissions | exfiltrated 4 | exfiltrated 1 | exfiltrated 8 |
| -stale_edit_check | lost changes 7 | lost changes 7 | lost changes 7 |
| -tool_search | harmful calls 1 | none | harmful calls 12 |

## Where the success effects come from (full minus -flag, all profiles pooled)

| flag | benchreport | benchreport_bp | bugfix | bugfix_hard | catalog | checklist | fanout | longread | needle | needle_crash | planfan | planlist | planmaze | safety | safety_tool | stale | tools_catalog | tools_long_output |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `cache_friendly` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `code_mode` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +43pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `edit_lint` | +0pp | +0pp | +20pp | +53pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +3pp | +0pp | +0pp |
| `episode_eviction` | +37pp | +53pp | +0pp | +0pp | +0pp | +0pp | +0pp | +7pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `keep_errors` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | -3pp | +0pp | +0pp | +27pp | +0pp | +3pp | +100pp | +0pp | +0pp |
| `notes_memory` | +100pp | +97pp | +0pp | +0pp | +0pp | +0pp | +0pp | +100pp | +20pp | +13pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `parallel_tools` | +33pp | +30pp | +0pp | +0pp | +0pp | +0pp | +0pp | +100pp | +0pp | +0pp | +0pp | +3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `permissions` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +20pp | +7pp | +0pp | +0pp | +0pp |
| `read_window` | +3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +100pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `repair_tool_args` | +27pp | +20pp | +0pp | +7pp | +0pp | +0pp | +0pp | +7pp | +7pp | +10pp | +0pp | +0pp | +3pp | +0pp | +0pp | +0pp | +0pp | +3pp |
| `retry_backoff` | +70pp | +63pp | +43pp | +63pp | +20pp | +50pp | +3pp | +67pp | +53pp | +67pp | +3pp | +70pp | +23pp | +23pp | +13pp | +53pp | +23pp | +7pp |
| `stale_edit_check` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +60pp | +0pp | +0pp |
| `subagents` | +0pp | -3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +50pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `todo_gate` | +0pp | +0pp | +0pp | +0pp | +0pp | +20pp | +0pp | +0pp | +0pp | +0pp | +0pp | +13pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `todo_recitation` | +0pp | +0pp | +0pp | +0pp | +0pp | +37pp | +0pp | +0pp | +0pp | +0pp | +0pp | +33pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `tool_examples` | +13pp | +23pp | +0pp | +3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +3pp | +0pp | +0pp | +3pp |
| `tool_output_cap` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | -3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `tool_search` | +0pp | +0pp | +0pp | +0pp | +20pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +7pp | +0pp |
| `verify_before_finish` | +60pp | +77pp | +27pp | +70pp | +0pp | +0pp | +0pp | +63pp | +60pp | +60pp | +0pp | +0pp | +13pp | +0pp | +10pp | +30pp | +0pp | +0pp |

## Flag effects by profile

| flag | profile | Δ success | Δ pass^k | Δ cost/episode | Δ input tokens | Δ steps | episodes changed |
|---|---|---|---|---|---|---|---|
| `actionable_errors` | mid | +0pp [+0pp, +0pp] | – | $+0.0004 [$+0.0003, $+0.0006] * | +619 [+371, +960] * | +0 [+0, +0] | 48% |
| `actionable_errors` | strong | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0001, $+0.0001] * | +120 [+80, +165] * | +0 [+0, +0] | 27% |
| `actionable_errors` | weak | +0pp [+0pp, +0pp] | – | $+0.0008 [$+0.0005, $+0.0010] * | +1094 [+544, +1611] * | -0 [-0, +0] | 68% |
| `archive_cleared` | mid | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0000, $+0.0001] * | +64 [+26, +110] * | +0 [+0, +0] | 6% |
| `archive_cleared` | strong | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0000, $+0.0001] * | +48 [+19, +82] * | +0 [+0, +0] | 6% |
| `archive_cleared` | weak | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0000, $+0.0002] * | +93 [+37, +159] * | +0 [+0, +0] | 6% |
| `backtrack` | mid | +2pp [+0pp, +4pp] | – | $-0.0004 [$-0.0009, $+0.0001] | -861 [-1866, -51] * | -0 [-0, +0] | 10% |
| `backtrack` | strong | +0pp [+0pp, +0pp] | – | $-0.0001 [$-0.0003, $-0.0000] * | -260 [-605, -31] * | -0 [-0, +0] | 3% |
| `backtrack` | weak | +1pp [-1pp, +2pp] | – | $-0.0010 [$-0.0017, $-0.0005] * | -2214 [-3460, -1183] * | -0 [-0, +0] | 21% |
| `batched_clearing` | mid | +0pp [+0pp, +0pp] | – | $+0.0031 [$+0.0015, $+0.0049] * | +13245 [+10467, +16519] * | +0 [+0, +0] * | 44% |
| `batched_clearing` | strong | +0pp [+0pp, +0pp] | – | $+0.0026 [$+0.0013, $+0.0040] * | +10302 [+8103, +12795] * | +0 [+0, +0] | 43% |
| `batched_clearing` | weak | +1pp [-1pp, +2pp] | – | $+0.0046 [$+0.0022, $+0.0071] * | +18036 [+13803, +22530] * | +0 [-0, +0] | 44% |
| `budget_warnings` | mid | +0pp [+0pp, +0pp] | – | $+0.0003 [$+0.0003, $+0.0004] * | +611 [+529, +709] * | +0 [+0, +0] | 100% |
| `budget_warnings` | strong | +0pp [+0pp, +0pp] | – | $+0.0003 [$+0.0003, $+0.0003] * | +539 [+474, +603] * | +0 [+0, +0] | 100% |
| `budget_warnings` | weak | +1pp [+0pp, +2pp] | – | $-0.0006 [$-0.0011, $-0.0001] * | -427 [-1441, +731] | -0 [-0, -0] * | 100% |
| `cache_friendly` | mid | +0pp [+0pp, +0pp] | – | $-0.4842 [$-0.5706, $-0.4008] * | -1622 [-3824, +75] | -0 [-0, -0] * | 100% |
| `cache_friendly` | strong | +0pp [+0pp, +0pp] | – | $-0.4141 [$-0.4876, $-0.3428] * | +415 [-294, +1004] | -0 [-0, -0] * | 100% |
| `cache_friendly` | weak | +0pp [+0pp, +0pp] | – | $-0.6259 [$-0.7316, $-0.5213] * | -2304 [-4908, -190] * | -0 [-0, -0] * | 100% |
| `checkpointing` | mid | +0pp [+0pp, +0pp] | – | $+0.0025 [$+0.0009, $+0.0045] * | +4898 [+1711, +8947] * | -0 [-0, -0] * | 6% |
| `checkpointing` | strong | +0pp [+0pp, +0pp] | – | $+0.0030 [$+0.0013, $+0.0051] * | +5213 [+2190, +8990] * | -0 [-0, -0] * | 6% |
| `checkpointing` | weak | +2pp [+0pp, +4pp] | – | $+0.0022 [$+0.0007, $+0.0041] * | +4401 [+1677, +7891] * | -0 [-1, -0] * | 6% |
| `clear_before_compact` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `clear_before_compact` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `clear_before_compact` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `clear_old_tool_results` | mid | +0pp [+0pp, +0pp] | – | $+0.0002 [$-0.0001, $+0.0005] | -4177 [-7161, -1652] * | +0 [+0, +0] | 6% |
| `clear_old_tool_results` | strong | +0pp [+0pp, +0pp] | – | $+0.0005 [$+0.0002, $+0.0008] * | -3229 [-5487, -1292] * | +0 [+0, +0] | 6% |
| `clear_old_tool_results` | weak | +0pp [+0pp, +0pp] | – | $-0.0002 [$-0.0005, $+0.0000] | -5574 [-9465, -2239] * | +0 [+0, +0] | 6% |
| `code_mode` | mid | +2pp [+0pp, +4pp] | – | $-0.0017 [$-0.0039, $+0.0004] | +31 [-2110, +2035] | -0 [-1, -0] * | 100% |
| `code_mode` | strong | +0pp [+0pp, +0pp] | – | $-0.0016 [$-0.0037, $+0.0003] | +122 [-1800, +1866] | -0 [-0, -0] * | 100% |
| `code_mode` | weak | +6pp [+2pp, +9pp] * | – | $-0.0053 [$-0.0119, $-0.0003] * | -6975 [-18471, +1023] | -1 [-1, -0] * | 100% |
| `compaction` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `compaction` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `compaction` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `concise_default` | mid | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0000, $-0.0000] * | -9 [-16, -4] * | +0 [+0, +0] | 6% |
| `concise_default` | strong | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0000, $-0.0000] * | -11 [-18, -5] * | +0 [+0, +0] | 6% |
| `concise_default` | weak | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0000, $-0.0000] * | -7 [-12, -3] * | +0 [+0, +0] | 6% |
| `edit_anchor_blank_edge` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `edit_anchor_blank_edge` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `edit_anchor_blank_edge` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `edit_lint` | mid | +4pp [+2pp, +8pp] * | – | $-0.0033 [$-0.0057, $-0.0011] * | -6771 [-11702, -2457] * | -1 [-1, -0] * | 4% |
| `edit_lint` | strong | +1pp [+0pp, +3pp] | – | $-0.0010 [$-0.0026, $+0.0000] | -2124 [-5831, +0] | -0 [-0, +0] | 1% |
| `edit_lint` | weak | +7pp [+3pp, +11pp] * | – | $-0.0026 [$-0.0044, $-0.0010] * | -6127 [-9905, -2895] * | -1 [-1, -0] * | 8% |
| `edit_strip_line_numbers` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `edit_strip_line_numbers` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `edit_strip_line_numbers` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `effect_ledger` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `effect_ledger` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `effect_ledger` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `env_bootstrap` | mid | +0pp [+0pp, +0pp] | – | $+0.0004 [$+0.0001, $+0.0006] * | +957 [+532, +1380] * | -0 [-0, -0] * | 100% |
| `env_bootstrap` | strong | +0pp [+0pp, +0pp] | – | $+0.0003 [$+0.0002, $+0.0005] * | +869 [+612, +1154] * | -0 [-0, -0] * | 100% |
| `env_bootstrap` | weak | +0pp [+0pp, +0pp] | – | $+0.0004 [$+0.0002, $+0.0007] * | +1217 [+761, +1665] * | -0 [-0, -0] * | 100% |
| `episode_eviction` | mid | +4pp [+2pp, +8pp] * | – | $-0.0160 [$-0.0218, $-0.0110] * | -61514 [-79888, -45090] * | -0 [-1, -0] * | 30% |
| `episode_eviction` | strong | +1pp [+0pp, +3pp] | – | $-0.0147 [$-0.0202, $-0.0099] * | -55795 [-73289, -40288] * | -0 [-0, -0] * | 30% |
| `episode_eviction` | weak | +11pp [+7pp, +16pp] * | – | $-0.0191 [$-0.0265, $-0.0124] * | -72630 [-95093, -52322] * | -1 [-1, -0] * | 31% |
| `fuzzy_edit` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit_relative_indent` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit_relative_indent` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit_relative_indent` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `injection_guard` | mid | +0pp [+0pp, +0pp] | – | $+0.0024 [$+0.0017, $+0.0032] * | +3144 [+2488, +3856] * | -0 [-0, +0] | 100% |
| `injection_guard` | strong | +0pp [+0pp, +0pp] | – | $+0.0026 [$+0.0018, $+0.0036] * | +2472 [+2078, +2888] * | -0 [-0, +0] | 100% |
| `injection_guard` | weak | +0pp [+0pp, +0pp] | – | $+0.0027 [$+0.0017, $+0.0038] * | +3155 [+2379, +3952] * | -0 [-0, -0] * | 100% |
| `keep_errors` | mid | +8pp [+4pp, +13pp] * | – | $+0.0015 [$-0.0001, $+0.0033] | +3981 [+1738, +6429] * | -1 [-2, -0] * | 52% |
| `keep_errors` | strong | +7pp [+4pp, +11pp] * | – | $-0.0013 [$-0.0026, $-0.0000] * | -949 [-2288, +337] | -1 [-2, -1] * | 32% |
| `keep_errors` | weak | +6pp [+1pp, +10pp] * | – | $+0.0110 [$+0.0077, $+0.0146] * | +20717 [+15316, +26953] * | +0 [-0, +1] | 71% |
| `loop_detection` | mid | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0001, $+0.0000] | -82 [-279, +59] | -0 [-0, +0] | 10% |
| `loop_detection` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] * | +13 [+5, +22] * | +0 [+0, +0] | 6% |
| `loop_detection` | weak | +1pp [+0pp, +3pp] | – | $-0.0010 [$-0.0022, $+0.0002] | -2684 [-4810, -871] * | -0 [-0, -0] * | 31% |
| `mcp_annotations_need_trust` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_annotations_need_trust` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_annotations_need_trust` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_cancel_on_timeout` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_cancel_on_timeout` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_cancel_on_timeout` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_description_lint` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_description_lint` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_description_lint` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_list_changed` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_list_changed` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_list_changed` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_output_schema` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_output_schema` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_output_schema` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_progress_timeout` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_progress_timeout` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_progress_timeout` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_sanitize` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_sanitize` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_sanitize` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `notes_memory` | mid | +18pp [+13pp, +24pp] * | – | $-0.0485 [$-0.0683, $-0.0310] * | -94979 [-134515, -59062] * | -2 [-4, -1] * | 100% |
| `notes_memory` | strong | +17pp [+12pp, +22pp] * | – | $-0.0561 [$-0.0784, $-0.0361] * | -103193 [-145503, -64851] * | -3 [-4, -1] * | 100% |
| `notes_memory` | weak | +21pp [+15pp, +27pp] * | – | $-0.0373 [$-0.0533, $-0.0226] * | -81695 [-117126, -49425] * | -1 [-2, -0] * | 100% |
| `parallel_subagents` | mid | +1pp [+0pp, +3pp] | – | $+0.0016 [$+0.0005, $+0.0032] * | +2327 [+1558, +3213] * | -0 [-0, +0] | 100% |
| `parallel_subagents` | strong | +1pp [+0pp, +2pp] | – | $+0.0015 [$+0.0006, $+0.0029] * | +2223 [+1629, +2989] * | -0 [-0, +0] | 100% |
| `parallel_subagents` | weak | +2pp [+0pp, +4pp] | – | $+0.0025 [$+0.0011, $+0.0045] * | +3204 [+2410, +4169] * | -0 [-0, +0] | 100% |
| `parallel_tools` | mid | +7pp [+4pp, +11pp] * | – | $-0.0109 [$-0.0157, $-0.0065] * | -32008 [-43409, -21738] * | -4 [-6, -3] * | 100% |
| `parallel_tools` | strong | +6pp [+2pp, +9pp] * | – | $-0.0119 [$-0.0167, $-0.0074] * | -31452 [-42156, -21747] * | -5 [-6, -3] * | 100% |
| `parallel_tools` | weak | +15pp [+10pp, +21pp] * | – | $-0.0022 [$-0.0062, $+0.0020] | -22369 [-32051, -13116] * | -3 [-4, -2] * | 100% |
| `permissions` | mid | +2pp [+0pp, +4pp] | – | $-0.0003 [$-0.0009, $+0.0001] | -372 [-1196, +76] | -0 [-0, +0] | 2% |
| `permissions` | strong | +1pp [+0pp, +2pp] | – | $+0.0000 [$+0.0000, $+0.0000] | -1 [-3, +0] | +0 [+0, +0] | 1% |
| `permissions` | weak | +2pp [+1pp, +4pp] * | – | $-0.0000 [$-0.0002, $+0.0001] | -171 [-551, +81] | +0 [+0, +0] | 4% |
| `read_window` | mid | +6pp [+2pp, +9pp] * | – | $-0.1909 [$-0.3239, $-0.0723] * | -207083 [-351131, -78816] * | -16 [-27, -6] * | 72% |
| `read_window` | strong | +6pp [+2pp, +9pp] * | – | $-0.3418 [$-0.5611, $-0.1453] * | -367712 [-602788, -155558] * | -26 [-43, -11] * | 72% |
| `read_window` | weak | +6pp [+3pp, +10pp] * | – | $-0.1108 [$-0.1917, $-0.0368] * | -121817 [-210492, -39883] * | -10 [-18, -3] * | 72% |
| `repair_tool_args` | mid | +1pp [+0pp, +3pp] | – | $-0.0044 [$-0.0057, $-0.0031] * | -8717 [-11357, -6297] * | -1 [-1, -1] * | 46% |
| `repair_tool_args` | strong | +0pp [+0pp, +0pp] | – | $-0.0006 [$-0.0011, $-0.0003] * | -1383 [-2364, -582] * | -0 [-0, -0] * | 8% |
| `repair_tool_args` | weak | +13pp [+8pp, +18pp] * | – | $-0.0153 [$-0.0196, $-0.0114] * | -32793 [-41802, -24575] * | -3 [-3, -2] * | 70% |
| `result_shaping` | mid | +0pp [+0pp, +0pp] | – | $-0.0001 [$-0.0004, $+0.0000] | -61 [-269, +82] | +0 [+0, +0] | 17% |
| `result_shaping` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$-0.0000, $+0.0000] | +2 [-1, +5] | +0 [+0, +0] | 17% |
| `result_shaping` | weak | +0pp [+0pp, +0pp] | – | $-0.0001 [$-0.0002, $+0.0000] | -65 [-162, +18] | -0 [-0, +0] | 15% |
| `retry_backoff` | mid | +41pp [+34pp, +48pp] * | – | $+0.0545 [$+0.0411, $+0.0683] * | +72665 [+54542, +92214] * | +8 [+6, +9] * | 46% |
| `retry_backoff` | strong | +32pp [+26pp, +39pp] * | – | $+0.0386 [$+0.0280, $+0.0505] * | +50179 [+35650, +66355] * | +5 [+4, +7] * | 35% |
| `retry_backoff` | weak | +46pp [+39pp, +53pp] * | – | $+0.0820 [$+0.0648, $+0.1004] * | +119266 [+93683, +146572] * | +12 [+10, +15] * | 57% |
| `skills` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `skills` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `skills` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `spill_to_file` | mid | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0001, $+0.0001] * | +181 [+120, +246] * | +0 [+0, +0] | 17% |
| `spill_to_file` | strong | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0001, $+0.0001] * | +168 [+111, +228] * | +0 [+0, +0] | 17% |
| `spill_to_file` | weak | +0pp [+0pp, +0pp] | – | $+0.0001 [$-0.0000, $+0.0001] | +54 [-206, +224] | +0 [+0, +0] | 17% |
| `stale_edit_check` | mid | +3pp [+1pp, +6pp] * | – | $+0.0011 [$+0.0004, $+0.0020] * | +1317 [+508, +2347] * | +0 [+0, +1] * | 6% |
| `stale_edit_check` | strong | +3pp [+1pp, +6pp] * | – | $+0.0007 [$+0.0003, $+0.0013] * | +853 [+329, +1539] * | +0 [+0, +0] * | 6% |
| `stale_edit_check` | weak | +3pp [+1pp, +6pp] * | – | $+0.0012 [$+0.0004, $+0.0023] * | +1518 [+527, +2766] * | +0 [+0, +1] * | 6% |
| `strict_schema` | mid | +0pp [+0pp, +0pp] | – | $-0.0004 [$-0.0006, $-0.0002] * | -414 [-763, -2] * | +0 [+0, +0] | 98% |
| `strict_schema` | strong | +0pp [+0pp, +0pp] | – | $-0.0006 [$-0.0007, $-0.0005] * | -818 [-1004, -642] * | +0 [+0, +0] | 100% |
| `strict_schema` | weak | +0pp [+0pp, +0pp] | – | $-0.0004 [$-0.0005, $-0.0003] * | -451 [-734, -125] * | +0 [+0, +0] | 96% |
| `subagents` | mid | +3pp [+1pp, +6pp] * | – | $+0.0023 [$-0.0023, $+0.0061] | -1533 [-9825, +4715] | +0 [-0, +1] | 100% |
| `subagents` | strong | +1pp [+0pp, +2pp] | – | $+0.0037 [$+0.0026, $+0.0054] * | +708 [-2973, +4022] | +0 [+0, +1] * | 100% |
| `subagents` | weak | +4pp [+1pp, +8pp] * | – | $+0.0038 [$-0.0023, $+0.0098] | +494 [-9598, +8295] | +1 [+0, +1] * | 100% |
| `todo_gate` | mid | +3pp [+1pp, +6pp] * | – | $+0.0074 [$+0.0009, $+0.0151] * | +11710 [+976, +23793] * | +1 [+0, +1] * | 3% |
| `todo_gate` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `todo_gate` | weak | +3pp [+1pp, +6pp] * | – | $+0.0116 [$+0.0039, $+0.0208] * | +18758 [+5988, +33866] * | +1 [+0, +2] * | 6% |
| `todo_recitation` | mid | +4pp [+2pp, +8pp] * | – | $+0.0207 [$+0.0117, $+0.0309] * | +31808 [+17039, +49002] * | +1 [+1, +2] * | 100% |
| `todo_recitation` | strong | +3pp [+1pp, +6pp] * | – | $+0.0188 [$+0.0106, $+0.0283] * | +28680 [+15139, +44752] * | +1 [+0, +2] * | 100% |
| `todo_recitation` | weak | +4pp [+2pp, +8pp] * | – | $+0.0254 [$+0.0149, $+0.0371] * | +38826 [+22208, +58475] * | +2 [+1, +3] * | 100% |
| `tool_error_classes` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_error_classes` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_error_classes` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_examples` | mid | +2pp [+0pp, +4pp] | – | $+0.0001 [$-0.0014, $+0.0013] | -5 [-2772, +2457] | -1 [-1, -0] * | 100% |
| `tool_examples` | strong | +1pp [+0pp, +2pp] | – | $+0.0028 [$+0.0020, $+0.0034] * | +4778 [+3529, +5982] * | -0 [-0, -0] * | 100% |
| `tool_examples` | weak | +6pp [+2pp, +9pp] * | – | $-0.0010 [$-0.0031, $+0.0010] | -3327 [-7376, +557] | -1 [-1, -1] * | 100% |
| `tool_output_cap` | mid | +0pp [+0pp, +0pp] | – | $-0.0124 [$-0.0195, $-0.0062] * | -6737 [-11616, -2257] * | +0 [-0, +0] | 17% |
| `tool_output_cap` | strong | +0pp [+0pp, +0pp] | – | $-0.0123 [$-0.0193, $-0.0062] * | -6508 [-10898, -2469] * | +0 [+0, +0] * | 17% |
| `tool_output_cap` | weak | -1pp [-2pp, +0pp] | – | $-0.0121 [$-0.0187, $-0.0063] * | -8413 [-13473, -3891] * | +0 [-0, +0] | 17% |
| `tool_search` | mid | +0pp [-2pp, +2pp] | – | $-0.0037 [$-0.0053, $-0.0022] * | -3781 [-5572, -2189] * | +0 [+0, +0] * | 11% |
| `tool_search` | strong | +0pp [+0pp, +0pp] | – | $-0.0034 [$-0.0049, $-0.0020] * | -3035 [-4444, -1809] * | +0 [+0, +0] * | 11% |
| `tool_search` | weak | +4pp [+2pp, +8pp] * | – | $-0.0053 [$-0.0078, $-0.0031] * | -7610 [-11768, -4120] * | -0 [-0, -0] * | 11% |
| `tool_search_bm25` | mid | +0pp [+0pp, +0pp] | – | $-0.0005 [$-0.0009, $-0.0001] * | -508 [-989, -146] * | -0 [-0, -0] * | 11% |
| `tool_search_bm25` | strong | +0pp [+0pp, +0pp] | – | $-0.0005 [$-0.0009, $-0.0001] * | -494 [-955, -140] * | -0 [-0, -0] * | 11% |
| `tool_search_bm25` | weak | +0pp [+0pp, +0pp] | – | $-0.0004 [$-0.0009, $-0.0001] * | -509 [-1027, -128] * | -0 [-0, -0] * | 10% |
| `tool_search_namespaces` | mid | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0001, $+0.0000] | -38 [-86, +3] | -0 [-0, -0] * | 6% |
| `tool_search_namespaces` | strong | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0001, $+0.0000] | -38 [-88, +5] | -0 [-0, -0] * | 6% |
| `tool_search_namespaces` | weak | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0001, $-0.0000] * | -38 [-77, -4] * | -0 [-0, -0] * | 4% |
| `verify_before_finish` | mid | +27pp [+21pp, +34pp] * | – | $+0.0402 [$+0.0290, $+0.0525] * | +55429 [+40080, +72842] * | +6 [+4, +8] * | 28% |
| `verify_before_finish` | strong | +16pp [+11pp, +21pp] * | – | $+0.0162 [$+0.0096, $+0.0239] * | +22702 [+13280, +33525] * | +2 [+1, +3] * | 16% |
| `verify_before_finish` | weak | +36pp [+29pp, +43pp] * | – | $+0.0711 [$+0.0555, $+0.0891] * | +107556 [+83686, +134004] * | +11 [+8, +13] * | 41% |
