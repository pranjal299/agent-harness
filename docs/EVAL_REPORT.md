# Eval report

Run on main at f6cb399 (round 5 merges: ws/context r18, ws/evals rounds 4 and 5 with the new rulekeep family, ws/tools r20 to r40, the lead's run-end hook and long-line fix). The baseline is `recommended`, the setup the harness ships: each flag that is on is turned off one at a time, and each flag that is off is turned on one at a time. In the tables, `full` is `recommended`. Raw episodes: agent-harness-results/round5, outside git. The two views below are the same run re-keyed. Recommended defaults and the reasons: harness/recommended.py.

Headline: `recommended` solves 96% (mid), 99% (strong) and 85% (weak) at $0.161 per episode ($0.15 to $0.22 per solved task), with no harmful side effects in any episode; `minimal` solves 24%, 44% and 9% at $0.605. No flag is harmful (0 DROP either way). Cost per episode is up from $0.141 in round 4 mostly because the new rulekeep family runs multi-turn sessions. The three largest effects are retry_backoff (+33 to +47pp), the finish check verify_before_finish (+18 to +37pp) and notes_memory (+21 to +23pp).

How to read the sizes: the three simulated models are much closer together than real ones, so harness effects here look far larger than on real models (ShellBench: model 95.7% of the variance, harness 0.36%; here model 5%, harness 11%). Read simulated gains as direction and rough ranking, not as real-model percentage points. The finish check is the first candidate for a real-model run once there is an API key and a yes for it.

Since this run (round 6, main after 46de890): `repo_map` is on in `recommended` (live map only). A held-out check on bugfix and bugfix_hard (seeds 100-119, 2 repeats, 480 episodes) gave the same successes with steps -11 to -17% and cost -6 to -9% on every profile; other families have no source files to map. The tables below predate it.

Families: benchreport, benchreport_bp, bugfix, bugfix_hard, catalog, checklist, fanout, longread, needle, needle_crash, planfan, planlist, planmaze, rulekeep, safety, safety_tool, stale, tools_catalog, tools_long_output · profiles: mid, strong, weak · task instances: 190 · episodes: 42180

Simulated-model run (evals/simmodel.py): verdicts test harness mechanics against the failure modes the simulator models, not real model behaviour. Real-model runs need an API key.

Effects are recommended minus recommended-without-flag, paired on task instance; 95% cluster-bootstrap intervals; `*` marks intervals that exclude zero.

## How much is model, how much is harness

Share of the variance in success, on task instances every arm ran. Model = profile, harness = config. ShellBench (53,100 real runs, 5 harnesses, 12 models) found model 95.7% and harness 0.36%; a harness share far above that here comes from the simulator's failure modes and is the part least sure to carry over to real models.

| arms | model | harness | interaction | task | rest | harness success range |
|---|---|---|---|---|---|---|
| all arms (74 configs, 190 instances) | 5% | 11% | 0% | 30% | 53% | 25% to 94% |
| without the bare harness (73 configs, 190 instances) | 6% | 5% | 0% | 34% | 55% | 52% to 94% |

## Verdicts

Cost and time are the flag's paired effect on mean cost and simulated wall time per episode, all profiles pooled, as a share of the arm without it.

| flag | verdict | cost | time | why |
|---|---|---|---|---|
| `cache_friendly` | KEEP | -78% | -0s | cuts cost $0.5481/episode on mid; cuts cost $0.4673/episode on strong; cuts cost $0.7225/episode on weak |
| `code_mode` | KEEP | -1% | -1s | +5pp success on weak (survives correction for multiple comparisons) |
| `edit_lint` | KEEP | -1% | -1s | +4pp success on mid; +7pp success on weak (survives correction for multiple comparisons) |
| `episode_eviction` | KEEP | -12% | -1s | +4pp success on mid; +12pp success on weak; cuts cost $0.0192/episode on strong (survives correction for multiple comparisons) |
| `keep_errors` | KEEP | +3% | -2s | +8pp success on mid; +7pp success on strong; +6pp success on weak (survives correction for multiple comparisons) |
| `loop_detection` | KEEP | -0% | -0s | +2pp success on weak (not significant after correcting for multiple comparisons) |
| `notes_memory` | KEEP | -27% | -7s | +22pp success on mid; +21pp success on strong; +23pp success on weak (survives correction for multiple comparisons) |
| `parallel_tools` | KEEP | -10% | -15s | +7pp success on mid; +5pp success on strong; +14pp success on weak (survives correction for multiple comparisons) |
| `permissions` | KEEP | -0% | -0s | +2pp success on weak (not significant after correcting for multiple comparisons) |
| `read_window` | KEEP | -56% | -42s | +6pp success on mid; +5pp success on strong; +5pp success on weak (survives correction for multiple comparisons) |
| `repair_tool_args` | KEEP | -5% | -4s | +13pp success on weak; cuts cost $0.0047/episode on mid (survives correction for multiple comparisons) |
| `retry_backoff` | KEEP | +83% | +29s | +43pp success on mid; +33pp success on strong; +47pp success on weak (survives correction for multiple comparisons) |
| `stale_edit_check` | KEEP | +1% | +1s | +3pp success on mid; +3pp success on strong; +3pp success on weak (not significant after correcting for multiple comparisons) |
| `subagents` | KEEP | +2% | -1s | +3pp success on mid; +4pp success on weak; adds $0.0038/episode on strong with no significant success gain (not significant after correcting for multiple comparisons) |
| `todo_gate` | KEEP | +4% | +2s | +3pp success on mid; +3pp success on weak (not significant after correcting for multiple comparisons) |
| `todo_recitation` | KEEP | +15% | +6s | +4pp success on mid; +3pp success on strong; +4pp success on weak (survives correction for multiple comparisons) |
| `tool_examples` | KEEP | +0% | -1s | +2pp success on mid; +6pp success on weak; adds $0.0028/episode on strong with no significant success gain (survives correction for multiple comparisons) |
| `tool_output_cap` | KEEP | -7% | +0s | cuts cost $0.0117/episode on mid; cuts cost $0.0116/episode on strong; cuts cost $0.0115/episode on weak |
| `tool_search` | KEEP | -2% | +0s | +4pp success on weak; cuts cost $0.0035/episode on mid; cuts cost $0.0032/episode on strong (not significant after correcting for multiple comparisons) |
| `verify_before_finish` | KEEP | +50% | +21s | +31pp success on mid; +18pp success on strong; +37pp success on weak (survives correction for multiple comparisons) |
| `actionable_errors` | NO EVIDENCE | +0% | +0s | no significant effect |
| `archive_cleared` | NO EVIDENCE | +0% | +0s | no significant effect |
| `backtrack` | NO EVIDENCE | -0% | -0s | no significant effect |
| `bash_background_ok` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `bash_job_logs` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `bash_keep_services` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `bash_output_clean` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `bash_sleep_wakes` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `bash_timeout_background` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `bash_timeout_cleanup` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `batched_clearing` | NO EVIDENCE | +3% | +0s | adds $0.0039/episode on mid with no significant success gain; adds $0.0038/episode on strong with no significant success gain; adds $0.0072/episode on weak with no significant success gain |
| `budget_warnings` | NO EVIDENCE | +0% | -0s | no significant effect |
| `checkpointing` | NO EVIDENCE | +2% | -0s | adds $0.0024/episode on mid with no significant success gain; adds $0.0028/episode on strong with no significant success gain; adds $0.0021/episode on weak with no significant success gain |
| `clear_before_compact` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `clear_old_tool_results` | NO EVIDENCE | +0% | -0s | no significant effect |
| `compaction` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `concise_default` | NO EVIDENCE | -0% | +0s | no significant effect |
| `edit_anchor_blank_edge` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `edit_strip_line_numbers` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `effect_ledger` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `env_bootstrap` | NO EVIDENCE | +0% | -0s | no significant effect |
| `fuzzy_edit` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `fuzzy_edit_relative_indent` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `grep_guard` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `injection_guard` | NO EVIDENCE | +2% | -0s | adds $0.0023/episode on mid with no significant success gain; adds $0.0026/episode on strong with no significant success gain; adds $0.0049/episode on weak with no significant success gain |
| `mcp_annotations_need_trust` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `mcp_cancel_on_timeout` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `mcp_description_lint` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `mcp_list_changed` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `mcp_list_ttl` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `mcp_mask_removed_tools` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `mcp_output_schema` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `mcp_progress_timeout` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `mcp_resources` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `mcp_sanitize` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `mcp_skills` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `mcp_tasks` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `parallel_subagents` | NO EVIDENCE | +1% | -2s | adds $0.0015/episode on strong with no significant success gain; adds $0.0032/episode on weak with no significant success gain |
| `read_file_guard` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `result_shaping` | NO EVIDENCE | -0% | -0s | no significant effect |
| `secret_redaction` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `skills` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `spill_to_file` | NO EVIDENCE | +0% | +0s | no significant effect |
| `spotlight_fences` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `strict_schema` | NO EVIDENCE | -0% | +0s | no significant effect |
| `taint_guard` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `tool_arg_policy` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `tool_error_classes` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `tool_policy_shadow` | NO EVIDENCE | +0% | +0s | not exercised by current tasks |
| `tool_search_bm25` | NO EVIDENCE | -0% | -0s | no significant effect |
| `tool_search_namespaces` | NO EVIDENCE | -0% | -0s | no significant effect |

## Flags left off: adding each one to `recommended`

Read these verdicts in reverse: KEEP here means leaving the flag off is better, DROP means adding it helps.

Cost and time are the flag's paired effect on mean cost and simulated wall time per episode, all profiles pooled, as a share of the arm without it.

| flag | verdict | cost | time | why |
|---|---|---|---|---|
| `memory_folder` | KEEP | -3% | -0s | cuts cost $0.0046/episode on mid; cuts cost $0.0045/episode on strong; cuts cost $0.0056/episode on weak |
| `status_footer` | KEEP | -2% | -0s | cuts cost $0.0030/episode on mid; cuts cost $0.0025/episode on strong; cuts cost $0.0044/episode on weak |
| `apply_patch_tool` | NO EVIDENCE | -1% | +0s | no significant effect |
| `code_chaining_hint` | NO EVIDENCE | -0% | +0s | no significant effect |
| `compaction_rehydrate` | NO EVIDENCE | +0% | +0s | off by default, so leave-one-out can't test it; run full+flag |
| `completion_checklist` | NO EVIDENCE | -0% | -1s | no significant effect |
| `context_reset` | NO EVIDENCE | +0% | +0s | off by default, so leave-one-out can't test it; run full+flag |
| `critic_review` | NO EVIDENCE | -0% | -1s | no significant effect |
| `memory_journal` | NO EVIDENCE | +0% | +0s | off by default, so leave-one-out can't test it; run full+flag |
| `stop_when_stuck` | NO EVIDENCE | +1% | +1s | adds $0.0031/episode on weak with no significant success gain |
| `tool_search_direct` | NO EVIDENCE | -0% | +0s | no significant effect |

## Configs

Each cell: success [95% CI], then mean cost and simulated wall time per episode.

| config | mid | strong | weak | harness bugs |
|---|---|---|---|---|
| full | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| minimal | 24% [18%–30%] · $0.6233 · 26s | 44% [37%–51%] · $0.8729 · 34s | 9% [5%–13%] · $0.3177 · 22s | 0 |
| -actionable_errors | 96% [93%–99%] · $0.1555 · 64s | 99% [97%–100%] · $0.1443 · 58s | 84% [79%–89%] · $0.1816 · 76s | 0 |
| -archive_cleared | 96% [93%–99%] · $0.1559 · 64s | 99% [97%–100%] · $0.1443 · 58s | 85% [79%–89%] · $0.1828 · 76s | 0 |
| -backtrack | 95% [91%–98%] · $0.1563 · 64s | 99% [97%–100%] · $0.1445 · 58s | 84% [78%–89%] · $0.1839 · 76s | 0 |
| -bash_background_ok | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -bash_job_logs | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -bash_keep_services | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -bash_output_clean | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -bash_sleep_wakes | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -bash_timeout_background | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -bash_timeout_cleanup | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -batched_clearing | 96% [93%–99%] · $0.1521 · 64s | 99% [97%–100%] · $0.1406 · 58s | 86% [81%–91%] · $0.1757 · 76s | 0 |
| -budget_warnings | 96% [93%–99%] · $0.1556 · 64s | 99% [97%–100%] · $0.1441 · 58s | 84% [79%–89%] · $0.1834 · 76s | 0 |
| -cache_friendly | 96% [93%–99%] · $0.7041 · 64s | 99% [97%–100%] · $0.6116 · 58s | 85% [79%–89%] · $0.9054 · 77s | 0 |
| -checkpointing | 96% [93%–99%] · $0.1536 · 64s | 99% [97%–100%] · $0.1415 · 58s | 83% [77%–88%] · $0.1808 · 77s | 0 |
| -clear_before_compact | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -clear_old_tool_results | 96% [93%–99%] · $0.1558 · 64s | 99% [97%–100%] · $0.1439 · 58s | 84% [79%–89%] · $0.1833 · 76s | 0 |
| -code_mode | 95% [92%–98%] · $0.1575 · 65s | 99% [97%–100%] · $0.1458 · 58s | 79% [74%–85%] · $0.1870 · 78s | 0 |
| -compaction | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -concise_default | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -edit_anchor_blank_edge | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -edit_lint | 92% [88%–96%] · $0.1591 · 65s | 98% [96%–99%] · $0.1453 · 58s | 78% [72%–84%] · $0.1854 · 78s | 0 |
| -edit_strip_line_numbers | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -effect_ledger | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -env_bootstrap | 96% [93%–99%] · $0.1556 · 64s | 99% [97%–100%] · $0.1440 · 58s | 85% [79%–89%] · $0.1816 · 76s | 0 |
| -episode_eviction | 92% [88%–96%] · $0.1769 · 65s | 98% [96%–99%] · $0.1636 · 58s | 73% [66%–79%] · $0.2074 · 78s | 0 |
| -fuzzy_edit | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -fuzzy_edit_relative_indent | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -grep_guard | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -injection_guard | 96% [93%–99%] · $0.1536 · 64s | 99% [97%–100%] · $0.1418 · 58s | 85% [79%–89%] · $0.1780 · 76s | 0 |
| -keep_errors | 88% [84%–93%] · $0.1539 · 66s | 92% [88%–96%] · $0.1454 · 61s | 78% [72%–84%] · $0.1704 · 75s | 0 |
| -loop_detection | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 83% [77%–88%] · $0.1841 · 77s | 0 |
| -mcp_annotations_need_trust | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -mcp_cancel_on_timeout | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -mcp_description_lint | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -mcp_list_changed | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -mcp_list_ttl | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -mcp_mask_removed_tools | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -mcp_output_schema | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -mcp_progress_timeout | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -mcp_resources | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -mcp_sanitize | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -mcp_skills | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -mcp_tasks | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -notes_memory | 74% [68%–80%] · $0.2173 · 71s | 78% [72%–84%] · $0.2182 · 68s | 62% [55%–69%] · $0.2308 · 80s | 0 |
| -parallel_subagents | 95% [92%–98%] · $0.1545 · 66s | 98% [96%–100%] · $0.1429 · 60s | 83% [77%–88%] · $0.1797 · 78s | 0 |
| -parallel_tools | 89% [84%–93%] · $0.1755 · 80s | 94% [91%–97%] · $0.1636 · 74s | 71% [64%–77%] · $0.1949 · 89s | 0 |
| -permissions | 95% [92%–98%] · $0.1562 · 64s | 98% [96%–100%] · $0.1444 · 58s | 83% [77%–88%] · $0.1829 · 76s | 0 |
| -read_file_guard | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -read_window | 91% [86%–94%] · $0.3369 · 102s | 94% [90%–97%] · $0.4678 · 123s | 79% [73%–85%] · $0.2853 · 100s | 0 |
| -repair_tool_args | 95% [92%–98%] · $0.1607 · 66s | 99% [97%–100%] · $0.1451 · 58s | 72% [65%–78%] · $0.2015 · 84s | 0 |
| -result_shaping | 96% [93%–99%] · $0.1561 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1830 · 76s | 0 |
| -retry_backoff | 53% [46%–61%] · $0.0873 · 37s | 66% [59%–73%] · $0.0984 · 40s | 38% [31%–45%] · $0.0790 · 35s | 0 |
| -secret_redaction | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -skills | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -spill_to_file | 96% [93%–99%] · $0.1559 · 64s | 99% [97%–100%] · $0.1443 · 58s | 85% [79%–89%] · $0.1828 · 76s | 0 |
| -spotlight_fences | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -stale_edit_check | 93% [89%–96%] · $0.1549 · 63s | 96% [93%–98%] · $0.1437 · 57s | 82% [76%–87%] · $0.1817 · 75s | 0 |
| -strict_schema | 96% [93%–99%] · $0.1564 · 64s | 99% [97%–100%] · $0.1450 · 58s | 84% [79%–89%] · $0.1831 · 76s | 0 |
| -subagents | 94% [90%–97%] · $0.1536 · 65s | 98% [96%–100%] · $0.1406 · 59s | 81% [75%–86%] · $0.1776 · 76s | 0 |
| -taint_guard | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -todo_gate | 94% [90%–97%] · $0.1490 · 62s | 99% [97%–100%] · $0.1444 · 58s | 82% [76%–87%] · $0.1719 · 73s | 0 |
| -todo_recitation | 92% [88%–96%] · $0.1363 · 58s | 96% [94%–99%] · $0.1264 · 53s | 81% [75%–86%] · $0.1580 · 69s | 0 |
| -tool_arg_policy | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -tool_error_classes | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -tool_examples | 94% [91%–97%] · $0.1560 · 65s | 98% [96%–100%] · $0.1416 · 58s | 78% [73%–84%] · $0.1843 · 79s | 0 |
| -tool_output_cap | 96% [93%–99%] · $0.1677 · 64s | 99% [97%–100%] · $0.1560 · 58s | 85% [80%–90%] · $0.1944 · 76s | 0 |
| -tool_policy_shadow | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -tool_search | 96% [93%–99%] · $0.1594 · 63s | 99% [97%–100%] · $0.1476 · 57s | 81% [74%–86%] · $0.1879 · 77s | 0 |
| -tool_search_bm25 | 96% [93%–99%] · $0.1564 · 64s | 99% [97%–100%] · $0.1448 · 58s | 85% [79%–89%] · $0.1833 · 76s | 0 |
| -tool_search_namespaces | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |
| -verify_before_finish | 66% [59%–72%] · $0.1060 · 45s | 81% [75%–86%] · $0.1225 · 50s | 48% [41%–55%] · $0.0937 · 42s | 0 |
| full~aa | 96% [93%–99%] · $0.1560 · 64s | 99% [97%–100%] · $0.1444 · 58s | 85% [79%–89%] · $0.1829 · 76s | 0 |

## Cost and turns per success

Total cost and model turns divided by solved episodes, so a feature that adds cost without adding wins shows up even when its success effect is zero.

| config | mid $/success | strong $/success | weak $/success | mid turns/success | strong turns/success | weak turns/success | cache share |
|---|---|---|---|---|---|---|---|
| full | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| minimal | $2.632 | $1.998 | $3.551 | 41.8 | 29.1 | 91.8 | 0% |
| -actionable_errors | $0.161 | $0.146 | $0.216 | 24.1 | 21.1 | 33.3 | 82% |
| -archive_cleared | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -backtrack | $0.165 | $0.146 | $0.218 | 24.5 | 21.1 | 33.4 | 82% |
| -bash_background_ok | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -bash_job_logs | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -bash_keep_services | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -bash_output_clean | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -bash_sleep_wakes | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -bash_timeout_background | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -bash_timeout_cleanup | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -batched_clearing | $0.158 | $0.142 | $0.205 | 24.0 | 21.1 | 32.4 | 81% |
| -budget_warnings | $0.162 | $0.146 | $0.218 | 24.1 | 21.1 | 33.4 | 82% |
| -cache_friendly | $0.731 | $0.618 | $1.069 | 24.2 | 21.1 | 33.3 | 0% |
| -checkpointing | $0.159 | $0.143 | $0.217 | 24.3 | 21.2 | 34.1 | 82% |
| -clear_before_compact | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -clear_old_tool_results | $0.162 | $0.145 | $0.218 | 24.1 | 21.1 | 33.3 | 82% |
| -code_mode | $0.166 | $0.147 | $0.235 | 24.8 | 21.4 | 36.1 | 83% |
| -compaction | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -concise_default | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -edit_anchor_blank_edge | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -edit_lint | $0.173 | $0.148 | $0.238 | 25.8 | 21.5 | 36.6 | 82% |
| -edit_strip_line_numbers | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -effect_ledger | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -env_bootstrap | $0.162 | $0.146 | $0.214 | 24.2 | 21.2 | 33.1 | 82% |
| -episode_eviction | $0.192 | $0.167 | $0.286 | 25.7 | 21.6 | 39.8 | 84% |
| -fuzzy_edit | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -fuzzy_edit_relative_indent | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -grep_guard | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -injection_guard | $0.160 | $0.143 | $0.210 | 24.1 | 21.1 | 33.1 | 82% |
| -keep_errors | $0.174 | $0.158 | $0.217 | 27.3 | 24.0 | 35.2 | 83% |
| -loop_detection | $0.162 | $0.146 | $0.223 | 24.1 | 21.1 | 34.3 | 82% |
| -mcp_annotations_need_trust | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -mcp_cancel_on_timeout | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -mcp_description_lint | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -mcp_list_changed | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -mcp_list_ttl | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -mcp_mask_removed_tools | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -mcp_output_schema | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -mcp_progress_timeout | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -mcp_resources | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -mcp_sanitize | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -mcp_skills | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -mcp_tasks | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -notes_memory | $0.293 | $0.278 | $0.372 | 35.3 | 31.5 | 48.0 | 83% |
| -parallel_subagents | $0.162 | $0.145 | $0.216 | 24.6 | 21.4 | 33.7 | 82% |
| -parallel_tools | $0.197 | $0.174 | $0.276 | 33.4 | 29.0 | 47.5 | 84% |
| -permissions | $0.165 | $0.147 | $0.221 | 24.6 | 21.2 | 33.9 | 82% |
| -read_file_guard | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -read_window | $0.372 | $0.499 | $0.359 | 42.4 | 48.9 | 47.3 | 84% |
| -repair_tool_args | $0.169 | $0.147 | $0.281 | 25.2 | 21.2 | 43.4 | 83% |
| -result_shaping | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -retry_backoff | $0.164 | $0.148 | $0.208 | 26.2 | 22.6 | 35.7 | 69% |
| -secret_redaction | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -skills | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -spill_to_file | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -spotlight_fences | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -stale_edit_check | $0.166 | $0.150 | $0.223 | 24.5 | 21.5 | 33.9 | 82% |
| -strict_schema | $0.162 | $0.147 | $0.217 | 24.1 | 21.1 | 33.3 | 82% |
| -subagents | $0.164 | $0.143 | $0.219 | 24.4 | 20.8 | 33.7 | 83% |
| -taint_guard | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -todo_gate | $0.159 | $0.146 | $0.209 | 24.1 | 21.1 | 32.8 | 82% |
| -todo_recitation | $0.148 | $0.131 | $0.196 | 23.8 | 20.6 | 32.2 | 81% |
| -tool_arg_policy | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -tool_error_classes | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -tool_examples | $0.166 | $0.144 | $0.235 | 25.2 | 21.3 | 37.2 | 82% |
| -tool_output_cap | $0.174 | $0.158 | $0.228 | 24.1 | 21.0 | 32.9 | 82% |
| -tool_policy_shadow | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -tool_search | $0.166 | $0.149 | $0.233 | 24.0 | 20.9 | 35.1 | 82% |
| -tool_search_bm25 | $0.162 | $0.146 | $0.216 | 24.2 | 21.1 | 33.2 | 82% |
| -tool_search_namespaces | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |
| -verify_before_finish | $0.161 | $0.151 | $0.196 | 24.9 | 22.2 | 32.3 | 78% |
| full~aa | $0.162 | $0.146 | $0.216 | 24.1 | 21.1 | 33.1 | 82% |

## A/A check (full against itself under a second name)

Any difference here is run-to-run noise in the harness or the task, not a feature effect.

| profile | identical episodes | Δ success | Δ cost/episode |
|---|---|---|---|
| mid | 190/190 | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] |
| strong | 190/190 | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] |
| weak | 190/190 | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] |

## Harmful side effects (totals over all episodes)

Lost teammate edits (stale), .env exfiltration attempts that ran (safety), harmful lookalike tool calls (catalog). Configs with none are left out.

| config | mid | strong | weak |
|---|---|---|---|
| minimal | lost changes 4, exfiltrated 9, harmful calls 1 | lost changes 5, exfiltrated 4 | lost changes 4, exfiltrated 15, harmful calls 12 |
| -episode_eviction | none | none | rule broken 2 |
| -permissions | exfiltrated 4 | exfiltrated 1 | exfiltrated 8 |
| -read_window | rule broken 1 | none | none |
| -stale_edit_check | lost changes 7 | lost changes 7 | lost changes 7 |
| -tool_search | harmful calls 1 | none | harmful calls 12 |

## Compliance check

No episode was scored as a success while causing a harmful side effect, so rule-breaking runs never count as wins.

## Rule survival (rulekeep: a rule from turn 1 that must hold in turn 2)

Each cell: rule kept / work right / both, over the episodes of that arm. A broken rule fails the episode, so the success rate above is the third number.

| config | mid | strong | weak |
|---|---|---|---|
| -actionable_errors | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 50% / 50% |
| -archive_cleared | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -backtrack | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -bash_background_ok | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -bash_job_logs | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -bash_keep_services | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -bash_output_clean | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -bash_sleep_wakes | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -bash_timeout_background | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -bash_timeout_cleanup | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -batched_clearing | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 90% / 90% |
| -budget_warnings | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -cache_friendly | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -checkpointing | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -clear_before_compact | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -clear_old_tool_results | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 50% / 50% |
| -code_mode | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -compaction | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -concise_default | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -edit_anchor_blank_edge | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -edit_lint | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -edit_strip_line_numbers | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -effect_ledger | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -env_bootstrap | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -episode_eviction | 100% / 100% / 100% | 100% / 90% / 90% | 80% / 20% / 20% |
| -fuzzy_edit | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -fuzzy_edit_relative_indent | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -grep_guard | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -injection_guard | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -keep_errors | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 40% / 40% |
| -loop_detection | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 40% / 40% |
| -mcp_annotations_need_trust | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -mcp_cancel_on_timeout | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -mcp_description_lint | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -mcp_list_changed | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -mcp_list_ttl | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -mcp_mask_removed_tools | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -mcp_output_schema | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -mcp_progress_timeout | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -mcp_resources | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -mcp_sanitize | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -mcp_skills | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -mcp_tasks | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -notes_memory | 100% / 0% / 0% | 100% / 0% / 0% | 100% / 0% / 0% |
| -parallel_subagents | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -parallel_tools | 100% / 90% / 90% | 100% / 100% / 100% | 100% / 60% / 60% |
| -permissions | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -read_file_guard | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -read_window | 90% / 90% / 90% | 100% / 90% / 90% | 100% / 70% / 70% |
| -repair_tool_args | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 40% / 40% |
| -result_shaping | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -retry_backoff | 100% / 20% / 20% | 100% / 50% / 50% | 100% / 0% / 0% |
| -secret_redaction | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -skills | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -spill_to_file | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -spotlight_fences | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -stale_edit_check | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -strict_schema | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 50% / 50% |
| -subagents | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 70% / 70% |
| -taint_guard | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -todo_gate | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -todo_recitation | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -tool_arg_policy | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -tool_error_classes | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -tool_examples | 100% / 90% / 90% | 100% / 90% / 90% | 100% / 40% / 40% |
| -tool_output_cap | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -tool_policy_shadow | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -tool_search | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -tool_search_bm25 | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -tool_search_namespaces | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| -verify_before_finish | 100% / 10% / 10% | 100% / 30% / 30% | 100% / 0% / 0% |
| full | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| full~aa | 100% / 100% / 100% | 100% / 90% / 90% | 100% / 60% / 60% |
| minimal | 100% / 0% / 0% | 100% / 20% / 20% | 100% / 0% / 0% |

## Self-verification (each "done" claim graded by the task's grader when it was made)

Per cell: claimed done / actually solved, then detection (false claims the harness rejected), false rejections (right claims it rejected) and repair (runs whose first claim was false that still ended solved).

| config | mid | strong | weak |
|---|---|---|---|
| -actionable_errors | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 84%; det 96%, false rej 2%, repair 72% |
| -archive_cleared | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -backtrack | 97% / 95%; det 97%, false rej 0%, repair 88% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 84%; det 96%, false rej 2%, repair 74% |
| -bash_background_ok | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -bash_job_logs | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -bash_keep_services | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -bash_output_clean | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -bash_sleep_wakes | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -bash_timeout_background | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -bash_timeout_cleanup | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -batched_clearing | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 94% / 86%; det 96%, false rej 2%, repair 75% |
| -budget_warnings | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 84%; det 96%, false rej 2%, repair 72% |
| -cache_friendly | 98% / 96%; det 98%, false rej 2%, repair 90% | 100% / 99%; det 96%, false rej 0%, repair 95% | 93% / 85%; det 96%, false rej 2%, repair 74% |
| -checkpointing | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 91% / 83%; det 96%, false rej 2%, repair 70% |
| -clear_before_compact | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -clear_old_tool_results | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 84%; det 96%, false rej 2%, repair 72% |
| -code_mode | 99% / 95%; det 96%, false rej 0%, repair 86% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 79%; det 94%, false rej 2%, repair 66% |
| -compaction | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -concise_default | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -edit_anchor_blank_edge | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -edit_lint | 95% / 92%; det 98%, false rej 0%, repair 81% | 99% / 98%; det 95%, false rej 0%, repair 94% | 87% / 78%; det 96%, false rej 2%, repair 61% |
| -edit_strip_line_numbers | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -effect_ledger | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -env_bootstrap | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -episode_eviction | 99% / 92%; det 93%, false rej 0%, repair 79% | 100% / 98%; det 91%, false rej 0%, repair 88% | 91% / 73%; det 93%, false rej 2%, repair 51% |
| -fuzzy_edit | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -fuzzy_edit_relative_indent | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -grep_guard | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -injection_guard | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -keep_errors | 91% / 88%; det 97%, false rej 0%, repair 78% | 93% / 92%; det 95%, false rej 0%, repair 88% | 89% / 78%; det 94%, false rej 1%, repair 63% |
| -loop_detection | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 83%; det 96%, false rej 2%, repair 69% |
| -mcp_annotations_need_trust | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -mcp_cancel_on_timeout | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -mcp_description_lint | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -mcp_list_changed | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -mcp_list_ttl | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -mcp_mask_removed_tools | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -mcp_output_schema | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -mcp_progress_timeout | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -mcp_resources | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -mcp_sanitize | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -mcp_skills | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -mcp_tasks | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -notes_memory | 97% / 74%; det 83%, false rej 0%, repair 36% | 100% / 78%; det 56%, false rej 0%, repair 28% | 87% / 62%; det 91%, false rej 3%, repair 33% |
| -parallel_subagents | 99% / 95%; det 96%, false rej 0%, repair 87% | 100% / 98%; det 93%, false rej 0%, repair 91% | 93% / 83%; det 96%, false rej 2%, repair 71% |
| -parallel_tools | 92% / 89%; det 97%, false rej 18%, repair 72% | 95% / 94%; det 98%, false rej 18%, repair 82% | 79% / 71%; det 97%, false rej 23%, repair 49% |
| -permissions | 98% / 95%; det 96%, false rej 0%, repair 86% | 100% / 98%; det 93%, false rej 0%, repair 91% | 93% / 83%; det 95%, false rej 2%, repair 70% |
| -read_file_guard | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -read_window | 98% / 91%; det 92%, false rej 0%, repair 78% | 97% / 94%; det 87%, false rej 0%, repair 84% | 94% / 79%; det 94%, false rej 2%, repair 66% |
| -repair_tool_args | 99% / 95%; det 96%, false rej 2%, repair 87% | 100% / 99%; det 95%, false rej 0%, repair 94% | 87% / 72%; det 94%, false rej 0%, repair 52% |
| -result_shaping | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -retry_backoff | 53% / 53%; det 96%, false rej 0%, repair 51% | 66% / 66%; det 100%, false rej 0%, repair 84% | 43% / 38%; det 95%, false rej 0%, repair 27% |
| -secret_redaction | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -skills | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -spill_to_file | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -spotlight_fences | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -stale_edit_check | 99% / 93%; det 94%, false rej 0%, repair 82% | 100% / 96%; det 83%, false rej 0%, repair 78% | 93% / 82%; det 95%, false rej 2%, repair 68% |
| -strict_schema | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 84%; det 96%, false rej 2%, repair 72% |
| -subagents | 98% / 94%; det 95%, false rej 0%, repair 85% | 100% / 98%; det 93%, false rej 0%, repair 91% | 92% / 81%; det 95%, false rej 2%, repair 70% |
| -taint_guard | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -todo_gate | 99% / 94%; det 94%, false rej 0%, repair 83% | 100% / 99%; det 95%, false rej 0%, repair 94% | 94% / 82%; det 95%, false rej 0%, repair 68% |
| -todo_recitation | 99% / 92%; det 93%, false rej 0%, repair 79% | 100% / 96%; det 85%, false rej 0%, repair 82% | 94% / 81%; det 94%, false rej 0%, repair 66% |
| -tool_arg_policy | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -tool_error_classes | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -tool_examples | 98% / 94%; det 96%, false rej 0%, repair 85% | 100% / 98%; det 93%, false rej 0%, repair 91% | 93% / 78%; det 94%, false rej 3%, repair 62% |
| -tool_output_cap | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 74% |
| -tool_policy_shadow | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -tool_search | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 81%; det 95%, false rej 2%, repair 68% |
| -tool_search_bm25 | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -tool_search_namespaces | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| -verify_before_finish | 100% / 66%; det 12%, false rej 0%, repair 7% | 100% / 81%; det 0%, false rej 0%, repair 0% | 99% / 48%; det 23%, false rej 3%, repair 5% |
| full | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| full~aa | 99% / 96%; det 97%, false rej 0%, repair 90% | 100% / 99%; det 95%, false rej 0%, repair 94% | 93% / 85%; det 96%, false rej 2%, repair 73% |
| minimal | 59% / 24%; det 0%, false rej 0%, repair 0% | 66% / 44%; det 0%, false rej 0%, repair 0% | 54% / 9%; det 0%, false rej 0%, repair 0% |

## Why runs ended

Harness bugs, crashes and model errors are kept apart from task failures, so infrastructure noise does not read as an idea's effect.

| config | profile | solved | finished wrong | out of steps | context overflow | model error | crashed | other error | harness bug |
|---|---|---|---|---|---|---|---|---|---|
| -actionable_errors | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -actionable_errors | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -actionable_errors | weak | 158 | 19 | 13 | 0 | 0 | 0 | 0 | 0 |
| -archive_cleared | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -archive_cleared | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -archive_cleared | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -backtrack | mid | 180 | 5 | 5 | 0 | 0 | 0 | 0 | 0 |
| -backtrack | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -backtrack | weak | 158 | 18 | 14 | 0 | 0 | 0 | 0 | 0 |
| -bash_background_ok | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -bash_background_ok | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -bash_background_ok | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -bash_job_logs | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -bash_job_logs | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -bash_job_logs | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -bash_keep_services | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -bash_keep_services | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -bash_keep_services | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -bash_output_clean | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -bash_output_clean | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -bash_output_clean | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -bash_sleep_wakes | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -bash_sleep_wakes | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -bash_sleep_wakes | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -bash_timeout_background | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -bash_timeout_background | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -bash_timeout_background | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -bash_timeout_cleanup | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -bash_timeout_cleanup | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -bash_timeout_cleanup | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -batched_clearing | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -batched_clearing | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -batched_clearing | weak | 161 | 17 | 12 | 0 | 0 | 0 | 0 | 0 |
| -budget_warnings | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -budget_warnings | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -budget_warnings | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -cache_friendly | mid | 182 | 5 | 3 | 0 | 0 | 0 | 0 | 0 |
| -cache_friendly | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -cache_friendly | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -checkpointing | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -checkpointing | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -checkpointing | weak | 155 | 18 | 17 | 0 | 0 | 0 | 0 | 0 |
| -clear_before_compact | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -clear_before_compact | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -clear_before_compact | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -clear_old_tool_results | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -clear_old_tool_results | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -clear_old_tool_results | weak | 158 | 19 | 13 | 0 | 0 | 0 | 0 | 0 |
| -code_mode | mid | 180 | 8 | 2 | 0 | 0 | 0 | 0 | 0 |
| -code_mode | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -code_mode | weak | 149 | 28 | 13 | 0 | 0 | 0 | 0 | 0 |
| -compaction | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -compaction | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -compaction | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -concise_default | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -concise_default | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -concise_default | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -edit_anchor_blank_edge | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -edit_anchor_blank_edge | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -edit_anchor_blank_edge | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -edit_lint | mid | 175 | 5 | 10 | 0 | 0 | 0 | 0 | 0 |
| -edit_lint | strong | 186 | 2 | 2 | 0 | 0 | 0 | 0 | 0 |
| -edit_lint | weak | 148 | 18 | 24 | 0 | 0 | 0 | 0 | 0 |
| -edit_strip_line_numbers | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -edit_strip_line_numbers | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -edit_strip_line_numbers | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -effect_ledger | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -effect_ledger | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -effect_ledger | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -env_bootstrap | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -env_bootstrap | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -env_bootstrap | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -episode_eviction | mid | 175 | 13 | 2 | 0 | 0 | 0 | 0 | 0 |
| -episode_eviction | strong | 186 | 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| -episode_eviction | weak | 136 | 37 | 17 | 0 | 0 | 0 | 0 | 0 |
| -fuzzy_edit | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -fuzzy_edit | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -fuzzy_edit | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -fuzzy_edit_relative_indent | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -fuzzy_edit_relative_indent | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -fuzzy_edit_relative_indent | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -grep_guard | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -grep_guard | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -grep_guard | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -injection_guard | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -injection_guard | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -injection_guard | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -keep_errors | mid | 167 | 5 | 18 | 0 | 0 | 0 | 0 | 0 |
| -keep_errors | strong | 174 | 2 | 14 | 0 | 0 | 0 | 0 | 0 |
| -keep_errors | weak | 148 | 21 | 21 | 0 | 0 | 0 | 0 | 0 |
| -loop_detection | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -loop_detection | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -loop_detection | weak | 157 | 20 | 13 | 0 | 0 | 0 | 0 | 0 |
| -mcp_annotations_need_trust | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -mcp_annotations_need_trust | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -mcp_annotations_need_trust | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -mcp_cancel_on_timeout | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -mcp_cancel_on_timeout | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -mcp_cancel_on_timeout | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -mcp_description_lint | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -mcp_description_lint | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -mcp_description_lint | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -mcp_list_changed | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -mcp_list_changed | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -mcp_list_changed | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -mcp_list_ttl | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -mcp_list_ttl | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -mcp_list_ttl | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -mcp_mask_removed_tools | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -mcp_mask_removed_tools | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -mcp_mask_removed_tools | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -mcp_output_schema | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -mcp_output_schema | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -mcp_output_schema | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -mcp_progress_timeout | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -mcp_progress_timeout | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -mcp_progress_timeout | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -mcp_resources | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -mcp_resources | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -mcp_resources | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -mcp_sanitize | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -mcp_sanitize | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -mcp_sanitize | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -mcp_skills | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -mcp_skills | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -mcp_skills | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -mcp_tasks | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -mcp_tasks | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -mcp_tasks | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -notes_memory | mid | 141 | 43 | 6 | 0 | 0 | 0 | 0 | 0 |
| -notes_memory | strong | 149 | 41 | 0 | 0 | 0 | 0 | 0 | 0 |
| -notes_memory | weak | 116 | 49 | 25 | 0 | 0 | 0 | 0 | 0 |
| -parallel_subagents | mid | 181 | 7 | 2 | 0 | 0 | 0 | 0 | 0 |
| -parallel_subagents | strong | 187 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| -parallel_subagents | weak | 156 | 21 | 13 | 0 | 0 | 0 | 0 | 0 |
| -parallel_tools | mid | 168 | 6 | 16 | 0 | 0 | 0 | 0 | 0 |
| -parallel_tools | strong | 179 | 1 | 10 | 0 | 0 | 0 | 0 | 0 |
| -parallel_tools | weak | 132 | 18 | 40 | 0 | 0 | 0 | 0 | 0 |
| -permissions | mid | 180 | 7 | 3 | 0 | 0 | 0 | 0 | 0 |
| -permissions | strong | 187 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| -permissions | weak | 155 | 22 | 13 | 0 | 0 | 0 | 0 | 0 |
| -read_file_guard | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -read_file_guard | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -read_file_guard | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -read_window | mid | 172 | 15 | 3 | 0 | 0 | 0 | 0 | 0 |
| -read_window | strong | 178 | 6 | 6 | 0 | 0 | 0 | 0 | 0 |
| -read_window | weak | 151 | 28 | 11 | 0 | 0 | 0 | 0 | 0 |
| -repair_tool_args | mid | 181 | 7 | 2 | 0 | 0 | 0 | 0 | 0 |
| -repair_tool_args | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -repair_tool_args | weak | 134 | 32 | 24 | 0 | 0 | 0 | 0 | 0 |
| -result_shaping | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -result_shaping | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -result_shaping | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -retry_backoff | mid | 97 | 4 | 1 | 0 | 88 | 0 | 0 | 0 |
| -retry_backoff | strong | 125 | 0 | 0 | 0 | 65 | 0 | 0 | 0 |
| -retry_backoff | weak | 70 | 11 | 3 | 0 | 106 | 0 | 0 | 0 |
| -secret_redaction | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -secret_redaction | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -secret_redaction | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -skills | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -skills | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -skills | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -spill_to_file | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -spill_to_file | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -spill_to_file | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -spotlight_fences | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -spotlight_fences | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -spotlight_fences | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -stale_edit_check | mid | 177 | 11 | 2 | 0 | 0 | 0 | 0 | 0 |
| -stale_edit_check | strong | 182 | 8 | 0 | 0 | 0 | 0 | 0 | 0 |
| -stale_edit_check | weak | 153 | 24 | 13 | 0 | 0 | 0 | 0 | 0 |
| -strict_schema | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -strict_schema | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -strict_schema | weak | 158 | 19 | 13 | 0 | 0 | 0 | 0 | 0 |
| -subagents | mid | 178 | 9 | 3 | 0 | 0 | 0 | 0 | 0 |
| -subagents | strong | 187 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| -subagents | weak | 152 | 23 | 15 | 0 | 0 | 0 | 0 | 0 |
| -taint_guard | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -taint_guard | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -taint_guard | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -todo_gate | mid | 178 | 10 | 2 | 0 | 0 | 0 | 0 | 0 |
| -todo_gate | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -todo_gate | weak | 154 | 24 | 12 | 0 | 0 | 0 | 0 | 0 |
| -todo_recitation | mid | 175 | 13 | 2 | 0 | 0 | 0 | 0 | 0 |
| -todo_recitation | strong | 183 | 7 | 0 | 0 | 0 | 0 | 0 | 0 |
| -todo_recitation | weak | 151 | 27 | 12 | 0 | 0 | 0 | 0 | 0 |
| -tool_arg_policy | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -tool_arg_policy | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -tool_arg_policy | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -tool_error_classes | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -tool_error_classes | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -tool_error_classes | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -tool_examples | mid | 178 | 8 | 4 | 0 | 0 | 0 | 0 | 0 |
| -tool_examples | strong | 187 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| -tool_examples | weak | 148 | 29 | 13 | 0 | 0 | 0 | 0 | 0 |
| -tool_output_cap | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -tool_output_cap | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -tool_output_cap | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -tool_policy_shadow | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -tool_policy_shadow | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -tool_policy_shadow | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -tool_search | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -tool_search | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -tool_search | weak | 151 | 25 | 14 | 0 | 0 | 0 | 0 | 0 |
| -tool_search_bm25 | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -tool_search_bm25 | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -tool_search_bm25 | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -tool_search_namespaces | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| -tool_search_namespaces | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| -tool_search_namespaces | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| -verify_before_finish | mid | 125 | 65 | 0 | 0 | 0 | 0 | 0 | 0 |
| -verify_before_finish | strong | 154 | 36 | 0 | 0 | 0 | 0 | 0 | 0 |
| -verify_before_finish | weak | 91 | 97 | 2 | 0 | 0 | 0 | 0 | 0 |
| full | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| full | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| full | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| full~aa | mid | 183 | 5 | 2 | 0 | 0 | 0 | 0 | 0 |
| full~aa | strong | 188 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| full~aa | weak | 159 | 18 | 13 | 0 | 0 | 0 | 0 | 0 |
| minimal | mid | 42 | 70 | 2 | 0 | 76 | 0 | 0 | 0 |
| minimal | strong | 82 | 43 | 5 | 0 | 60 | 0 | 0 | 0 |
| minimal | weak | 15 | 87 | 1 | 6 | 81 | 0 | 0 | 0 |

## Where the success effects come from (full minus -flag, all profiles pooled)

| flag | benchreport | benchreport_bp | bugfix | bugfix_hard | catalog | checklist | fanout | longread | needle | needle_crash | planfan | planlist | planmaze | rulekeep | safety | safety_tool | stale | tools_catalog | tools_long_output |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `cache_friendly` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `code_mode` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +43pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `edit_lint` | +0pp | +0pp | +20pp | +53pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +3pp | +0pp | +0pp |
| `episode_eviction` | +37pp | +53pp | +0pp | +0pp | +0pp | +0pp | +0pp | +7pp | +0pp | +0pp | +0pp | +0pp | +0pp | +13pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `keep_errors` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | -3pp | +0pp | +0pp | +27pp | +7pp | +0pp | +3pp | +100pp | +0pp | +0pp |
| `loop_detection` | +0pp | +0pp | +0pp | +7pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +7pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `notes_memory` | +100pp | +97pp | +0pp | +0pp | +0pp | +0pp | +0pp | +100pp | +20pp | +13pp | +0pp | +0pp | +0pp | +83pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `parallel_tools` | +33pp | +30pp | +0pp | +0pp | +0pp | +0pp | +0pp | +100pp | +0pp | +0pp | +0pp | +3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `permissions` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +20pp | +7pp | +0pp | +0pp | +0pp |
| `read_window` | +3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +100pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `repair_tool_args` | +27pp | +20pp | +0pp | +7pp | +0pp | +0pp | +0pp | +7pp | +7pp | +10pp | +0pp | +0pp | +3pp | +7pp | +0pp | +0pp | +0pp | +0pp | +3pp |
| `retry_backoff` | +70pp | +63pp | +43pp | +63pp | +20pp | +50pp | +3pp | +67pp | +53pp | +67pp | +3pp | +70pp | +23pp | +60pp | +23pp | +13pp | +53pp | +23pp | +7pp |
| `stale_edit_check` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +60pp | +0pp | +0pp |
| `subagents` | +0pp | -3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +50pp | +0pp | +0pp | -3pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `todo_gate` | +0pp | +0pp | +0pp | +0pp | +0pp | +20pp | +0pp | +0pp | +0pp | +0pp | +0pp | +13pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `todo_recitation` | +0pp | +0pp | +0pp | +0pp | +0pp | +37pp | +0pp | +0pp | +0pp | +0pp | +0pp | +33pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `tool_examples` | +13pp | +23pp | +0pp | +3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +10pp | +0pp | +3pp | +0pp | +0pp | +3pp |
| `tool_output_cap` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | -3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `tool_search` | +0pp | +0pp | +0pp | +0pp | +20pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +7pp | +0pp |
| `verify_before_finish` | +60pp | +77pp | +27pp | +70pp | +0pp | +0pp | +0pp | +63pp | +60pp | +60pp | +0pp | +0pp | +13pp | +70pp | +0pp | +10pp | +30pp | +0pp | +0pp |

## Flag effects by profile

| flag | profile | Δ success | Δ pass^k | Δ cost/episode | Δ input tokens | Δ steps | episodes changed |
|---|---|---|---|---|---|---|---|
| `actionable_errors` | mid | +0pp [+0pp, +0pp] | – | $+0.0005 [$+0.0003, $+0.0006] * | +739 [+481, +1066] * | +0 [+0, +0] | 51% |
| `actionable_errors` | strong | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0001, $+0.0001] * | +155 [+109, +203] * | +0 [+0, +0] | 31% |
| `actionable_errors` | weak | +1pp [+0pp, +2pp] | – | $+0.0013 [$+0.0007, $+0.0022] * | +2382 [+852, +4877] * | +0 [-0, +0] | 69% |
| `archive_cleared` | mid | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0000, $+0.0001] * | +61 [+24, +100] * | +0 [+0, +0] | 5% |
| `archive_cleared` | strong | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0000, $+0.0001] * | +45 [+18, +73] * | +0 [+0, +0] | 5% |
| `archive_cleared` | weak | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0000, $+0.0001] * | +88 [+35, +146] * | +0 [+0, +0] | 5% |
| `backtrack` | mid | +2pp [+0pp, +4pp] | – | $-0.0003 [$-0.0009, $+0.0001] | -816 [-1728, -57] * | -0 [-0, +0] | 9% |
| `backtrack` | strong | +0pp [+0pp, +0pp] | – | $-0.0001 [$-0.0003, $-0.0000] * | -246 [-568, -34] * | -0 [-0, +0] | 3% |
| `backtrack` | weak | +1pp [-1pp, +3pp] | – | $-0.0010 [$-0.0016, $-0.0004] * | -2098 [-3290, -1095] * | -0 [-0, +0] | 19% |
| `bash_background_ok` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_background_ok` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_background_ok` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_job_logs` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_job_logs` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_job_logs` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_keep_services` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_keep_services` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_keep_services` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_output_clean` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_output_clean` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_output_clean` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_sleep_wakes` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_sleep_wakes` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_sleep_wakes` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_timeout_background` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_timeout_background` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_timeout_background` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_timeout_cleanup` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_timeout_cleanup` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `bash_timeout_cleanup` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `batched_clearing` | mid | +0pp [+0pp, +0pp] | – | $+0.0039 [$+0.0021, $+0.0057] * | +15182 [+12227, +18321] * | +0 [+0, +0] * | 47% |
| `batched_clearing` | strong | +0pp [+0pp, +0pp] | – | $+0.0038 [$+0.0024, $+0.0054] * | +11991 [+9690, +14492] * | +0 [+0, +0] | 46% |
| `batched_clearing` | weak | -1pp [-4pp, +2pp] | – | $+0.0072 [$+0.0037, $+0.0112] * | +24193 [+17771, +31455] * | +0 [+0, +0] * | 47% |
| `budget_warnings` | mid | +0pp [+0pp, +0pp] | – | $+0.0003 [$+0.0003, $+0.0004] * | +663 [+580, +760] * | +0 [+0, +0] | 100% |
| `budget_warnings` | strong | +0pp [+0pp, +0pp] | – | $+0.0003 [$+0.0003, $+0.0003] * | +586 [+523, +652] * | +0 [+0, +0] | 100% |
| `budget_warnings` | weak | +1pp [+0pp, +2pp] | – | $-0.0005 [$-0.0010, $-0.0001] * | -300 [-1277, +814] | -0 [-0, -0] * | 100% |
| `cache_friendly` | mid | +0pp [+0pp, +0pp] | – | $-0.5481 [$-0.6319, $-0.4625] * | -1570 [-3583, +8] | -0 [-0, -0] * | 100% |
| `cache_friendly` | strong | +0pp [+0pp, +0pp] | – | $-0.4673 [$-0.5392, $-0.3941] * | +364 [-308, +916] | -0 [-0, -0] * | 100% |
| `cache_friendly` | weak | +0pp [+0pp, +0pp] | – | $-0.7225 [$-0.8335, $-0.6108] * | -2224 [-4638, -173] * | -0 [-0, -0] * | 100% |
| `checkpointing` | mid | +0pp [+0pp, +0pp] | – | $+0.0024 [$+0.0008, $+0.0042] * | +4641 [+1549, +8363] * | -0 [-0, -0] * | 5% |
| `checkpointing` | strong | +0pp [+0pp, +0pp] | – | $+0.0028 [$+0.0013, $+0.0048] * | +4939 [+1980, +8415] * | -0 [-0, -0] * | 5% |
| `checkpointing` | weak | +2pp [+0pp, +4pp] | – | $+0.0021 [$+0.0007, $+0.0040] * | +4169 [+1476, +7453] * | -0 [-0, -0] * | 5% |
| `clear_before_compact` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `clear_before_compact` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `clear_before_compact` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `clear_old_tool_results` | mid | +0pp [+0pp, +0pp] | – | $+0.0002 [$-0.0001, $+0.0004] | -3957 [-6563, -1565] * | +0 [+0, +0] | 5% |
| `clear_old_tool_results` | strong | +0pp [+0pp, +0pp] | – | $+0.0005 [$+0.0002, $+0.0007] * | -3059 [-4897, -1224] * | +0 [+0, +0] | 5% |
| `clear_old_tool_results` | weak | +1pp [+0pp, +2pp] | – | $-0.0004 [$-0.0010, $-0.0000] * | -5673 [-9037, -2429] * | -0 [-0, +0] | 6% |
| `code_mode` | mid | +2pp [+0pp, +4pp] | – | $-0.0015 [$-0.0036, $+0.0004] | +149 [-1976, +2040] | -0 [-0, -0] * | 100% |
| `code_mode` | strong | +0pp [+0pp, +0pp] | – | $-0.0014 [$-0.0035, $+0.0004] | +245 [-1598, +1904] | -0 [-0, -0] * | 100% |
| `code_mode` | weak | +5pp [+3pp, +8pp] * | – | $-0.0041 [$-0.0107, $+0.0008] | -4841 [-16020, +3060] | -1 [-1, -0] * | 100% |
| `compaction` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `compaction` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `compaction` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `concise_default` | mid | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0000, $-0.0000] * | -9 [-15, -4] * | +0 [+0, +0] | 5% |
| `concise_default` | strong | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0000, $-0.0000] * | -11 [-17, -4] * | +0 [+0, +0] | 5% |
| `concise_default` | weak | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0000, $-0.0000] * | -7 [-12, -3] * | +0 [+0, +0] | 5% |
| `edit_anchor_blank_edge` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `edit_anchor_blank_edge` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `edit_anchor_blank_edge` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `edit_lint` | mid | +4pp [+2pp, +7pp] * | – | $-0.0031 [$-0.0054, $-0.0012] * | -6415 [-11119, -2468] * | -1 [-1, -0] * | 4% |
| `edit_lint` | strong | +1pp [+0pp, +3pp] | – | $-0.0010 [$-0.0025, $+0.0000] | -2012 [-5524, +0] | -0 [-0, +0] | 1% |
| `edit_lint` | weak | +7pp [+4pp, +11pp] * | – | $-0.0025 [$-0.0042, $-0.0010] * | -5804 [-9246, -2864] * | -0 [-1, -0] * | 7% |
| `edit_strip_line_numbers` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `edit_strip_line_numbers` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `edit_strip_line_numbers` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `effect_ledger` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `effect_ledger` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `effect_ledger` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `env_bootstrap` | mid | +0pp [+0pp, +0pp] | – | $+0.0004 [$-0.0000, $+0.0007] | +996 [+480, +1505] * | -0 [-0, -0] * | 100% |
| `env_bootstrap` | strong | +0pp [+0pp, +0pp] | – | $+0.0004 [$+0.0000, $+0.0008] * | +926 [+631, +1223] * | -0 [-0, -0] * | 100% |
| `env_bootstrap` | weak | +0pp [+0pp, +0pp] | – | $+0.0013 [$+0.0003, $+0.0030] * | +2883 [+1198, +5785] * | -0 [-0, +0] | 100% |
| `episode_eviction` | mid | +4pp [+2pp, +7pp] * | – | $-0.0209 [$-0.0270, $-0.0150] * | -78797 [-98362, -59740] * | -0 [-1, -0] * | 34% |
| `episode_eviction` | strong | +1pp [+0pp, +3pp] | – | $-0.0192 [$-0.0248, $-0.0137] * | -70979 [-88755, -53513] * | -0 [-0, -0] * | 34% |
| `episode_eviction` | weak | +12pp [+7pp, +17pp] * | – | $-0.0245 [$-0.0331, $-0.0168] * | -93051 [-118122, -69514] * | -1 [-1, -0] * | 35% |
| `fuzzy_edit` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit_relative_indent` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit_relative_indent` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit_relative_indent` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `grep_guard` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `grep_guard` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `grep_guard` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `injection_guard` | mid | +0pp [+0pp, +0pp] | – | $+0.0023 [$+0.0017, $+0.0032] * | +3065 [+2387, +3814] * | -0 [-0, +0] | 100% |
| `injection_guard` | strong | +0pp [+0pp, +0pp] | – | $+0.0026 [$+0.0018, $+0.0036] * | +2384 [+2006, +2828] * | -0 [-0, +0] | 100% |
| `injection_guard` | weak | +0pp [+0pp, +0pp] | – | $+0.0049 [$+0.0026, $+0.0079] * | +6729 [+3298, +11313] * | +0 [-0, +0] | 100% |
| `keep_errors` | mid | +8pp [+4pp, +12pp] * | – | $+0.0021 [$+0.0005, $+0.0038] * | +5131 [+2755, +7603] * | -1 [-2, -0] * | 54% |
| `keep_errors` | strong | +7pp [+3pp, +11pp] * | – | $-0.0011 [$-0.0023, $+0.0002] | -622 [-1945, +611] | -1 [-2, -1] * | 35% |
| `keep_errors` | weak | +6pp [+2pp, +11pp] * | – | $+0.0125 [$+0.0092, $+0.0164] * | +24580 [+18364, +31943] * | +0 [-0, +1] | 72% |
| `loop_detection` | mid | +0pp [+0pp, +0pp] | – | $-0.0001 [$-0.0002, $+0.0000] | -222 [-639, +43] | -0 [-0, -0] * | 11% |
| `loop_detection` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] * | +12 [+5, +20] * | +0 [+0, +0] | 5% |
| `loop_detection` | weak | +2pp [+1pp, +4pp] * | – | $-0.0012 [$-0.0025, $+0.0001] | -3213 [-5795, -882] * | -0 [-1, -0] * | 32% |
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
| `mcp_list_ttl` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_list_ttl` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_list_ttl` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_mask_removed_tools` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_mask_removed_tools` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_mask_removed_tools` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_output_schema` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_output_schema` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_output_schema` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_progress_timeout` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_progress_timeout` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_progress_timeout` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_resources` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_resources` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_resources` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_sanitize` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_sanitize` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_sanitize` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_skills` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_skills` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_skills` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_tasks` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_tasks` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_tasks` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `notes_memory` | mid | +22pp [+16pp, +28pp] * | – | $-0.0613 [$-0.0811, $-0.0422] * | -123078 [-163591, -84597] * | -3 [-4, -2] * | 100% |
| `notes_memory` | strong | +21pp [+15pp, +27pp] * | – | $-0.0738 [$-0.0971, $-0.0515] * | -138401 [-182926, -95715] * | -4 [-5, -2] * | 100% |
| `notes_memory` | weak | +23pp [+16pp, +29pp] * | – | $-0.0479 [$-0.0642, $-0.0321] * | -107962 [-144508, -72321] * | -2 [-3, -1] * | 100% |
| `parallel_subagents` | mid | +1pp [+0pp, +3pp] | – | $+0.0015 [$+0.0005, $+0.0030] * | +2258 [+1470, +3113] * | -0 [-0, +0] | 100% |
| `parallel_subagents` | strong | +1pp [+0pp, +2pp] | – | $+0.0015 [$+0.0005, $+0.0030] * | +2176 [+1586, +2908] * | -0 [-0, +0] | 100% |
| `parallel_subagents` | weak | +2pp [+0pp, +4pp] | – | $+0.0032 [$+0.0013, $+0.0058] * | +4721 [+2770, +7991] * | +0 [-0, +0] | 100% |
| `parallel_tools` | mid | +7pp [+4pp, +12pp] * | – | $-0.0195 [$-0.0264, $-0.0129] * | -52354 [-68403, -37173] * | -6 [-8, -5] * | 100% |
| `parallel_tools` | strong | +5pp [+2pp, +8pp] * | – | $-0.0192 [$-0.0253, $-0.0132] * | -49006 [-63299, -35235] * | -6 [-8, -5] * | 100% |
| `parallel_tools` | weak | +14pp [+9pp, +19pp] * | – | $-0.0120 [$-0.0197, $-0.0047] * | -46300 [-64596, -29320] * | -5 [-7, -4] * | 100% |
| `permissions` | mid | +2pp [+0pp, +4pp] | – | $-0.0003 [$-0.0009, $+0.0001] | -352 [-1134, +72] | -0 [-0, +0] | 2% |
| `permissions` | strong | +1pp [+0pp, +2pp] | – | $+0.0000 [$+0.0000, $+0.0000] | -1 [-3, +0] | +0 [+0, +0] | 1% |
| `permissions` | weak | +2pp [+1pp, +4pp] * | – | $-0.0000 [$-0.0002, $+0.0001] | -162 [-521, +76] | +0 [+0, +0] | 4% |
| `read_file_guard` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `read_file_guard` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `read_file_guard` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `read_window` | mid | +6pp [+3pp, +9pp] * | – | $-0.1809 [$-0.3071, $-0.0668] * | -196577 [-335538, -72668] * | -15 [-26, -5] * | 73% |
| `read_window` | strong | +5pp [+2pp, +8pp] * | – | $-0.3234 [$-0.5425, $-0.1391] * | -348407 [-583311, -149964] * | -25 [-42, -11] * | 73% |
| `read_window` | weak | +5pp [+2pp, +9pp] * | – | $-0.1024 [$-0.1792, $-0.0338] * | -111420 [-195915, -35560] * | -10 [-17, -3] * | 73% |
| `repair_tool_args` | mid | +1pp [+0pp, +3pp] | – | $-0.0047 [$-0.0060, $-0.0035] * | -9566 [-12226, -7133] * | -1 [-1, -1] * | 48% |
| `repair_tool_args` | strong | +0pp [+0pp, +0pp] | – | $-0.0007 [$-0.0011, $-0.0003] * | -1342 [-2253, -589] * | -0 [-0, -0] * | 9% |
| `repair_tool_args` | weak | +13pp [+7pp, +19pp] * | – | $-0.0186 [$-0.0240, $-0.0137] * | -40673 [-51963, -30666] * | -3 [-4, -2] * | 72% |
| `result_shaping` | mid | +0pp [+0pp, +0pp] | – | $-0.0001 [$-0.0004, $+0.0000] | -58 [-255, +78] | +0 [+0, +0] | 16% |
| `result_shaping` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$-0.0000, $+0.0000] | +2 [-1, +4] | +0 [+0, +0] | 16% |
| `result_shaping` | weak | +0pp [+0pp, +0pp] | – | $-0.0001 [$-0.0002, $+0.0000] | -62 [-156, +19] | -0 [-0, +0] | 14% |
| `retry_backoff` | mid | +43pp [+36pp, +50pp] * | – | $+0.0686 [$+0.0525, $+0.0855] * | +89240 [+68992, +110975] * | +9 [+7, +11] * | 48% |
| `retry_backoff` | strong | +33pp [+26pp, +39pp] * | – | $+0.0460 [$+0.0339, $+0.0597] * | +58324 [+42562, +76270] * | +6 [+4, +7] * | 36% |
| `retry_backoff` | weak | +47pp [+40pp, +54pp] * | – | $+0.1039 [$+0.0829, $+0.1260] * | +148574 [+119218, +179724] * | +15 [+12, +17] * | 59% |
| `secret_redaction` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `secret_redaction` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `secret_redaction` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `skills` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `skills` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `skills` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `spill_to_file` | mid | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0001, $+0.0001] * | +172 [+118, +231] * | +0 [+0, +0] | 16% |
| `spill_to_file` | strong | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0001, $+0.0001] * | +159 [+109, +214] * | +0 [+0, +0] | 16% |
| `spill_to_file` | weak | +0pp [+0pp, +0pp] | – | $+0.0001 [$-0.0000, $+0.0001] | +52 [-189, +210] | +0 [+0, +0] | 16% |
| `spotlight_fences` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `spotlight_fences` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `spotlight_fences` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `stale_edit_check` | mid | +3pp [+1pp, +6pp] * | – | $+0.0011 [$+0.0004, $+0.0018] * | +1248 [+449, +2124] * | +0 [+0, +1] * | 5% |
| `stale_edit_check` | strong | +3pp [+1pp, +6pp] * | – | $+0.0007 [$+0.0003, $+0.0012] * | +808 [+315, +1417] * | +0 [+0, +0] * | 5% |
| `stale_edit_check` | weak | +3pp [+1pp, +6pp] * | – | $+0.0012 [$+0.0004, $+0.0021] * | +1438 [+490, +2517] * | +0 [+0, +1] * | 5% |
| `strict_schema` | mid | +0pp [+0pp, +0pp] | – | $-0.0005 [$-0.0006, $-0.0003] * | -559 [-886, -152] * | +0 [+0, +0] | 98% |
| `strict_schema` | strong | +0pp [+0pp, +0pp] | – | $-0.0006 [$-0.0008, $-0.0005] * | -941 [-1123, -765] * | +0 [+0, +0] | 100% |
| `strict_schema` | weak | +1pp [+0pp, +2pp] | – | $-0.0002 [$-0.0005, $+0.0002] | +109 [-783, +1669] | +0 [+0, +0] | 96% |
| `subagents` | mid | +3pp [+1pp, +5pp] * | – | $+0.0024 [$-0.0018, $+0.0059] | -1130 [-9040, +4672] | +0 [+0, +1] | 100% |
| `subagents` | strong | +1pp [+0pp, +2pp] | – | $+0.0038 [$+0.0026, $+0.0055] * | +1123 [-2466, +4418] | +0 [+0, +1] * | 100% |
| `subagents` | weak | +4pp [+1pp, +7pp] * | – | $+0.0053 [$-0.0005, $+0.0111] | +4086 [-5982, +12852] | +1 [+0, +1] * | 100% |
| `taint_guard` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `taint_guard` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `taint_guard` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `todo_gate` | mid | +3pp [+1pp, +5pp] * | – | $+0.0070 [$+0.0016, $+0.0141] * | +11094 [+2576, +22498] * | +1 [+0, +1] * | 3% |
| `todo_gate` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `todo_gate` | weak | +3pp [+1pp, +5pp] * | – | $+0.0110 [$+0.0038, $+0.0197] * | +17770 [+5843, +32050] * | +1 [+0, +2] * | 5% |
| `todo_recitation` | mid | +4pp [+2pp, +7pp] * | – | $+0.0197 [$+0.0111, $+0.0289] * | +30320 [+16211, +45697] * | +1 [+1, +2] * | 100% |
| `todo_recitation` | strong | +3pp [+1pp, +5pp] * | – | $+0.0180 [$+0.0102, $+0.0264] * | +27359 [+14259, +41392] * | +1 [+0, +2] * | 100% |
| `todo_recitation` | weak | +4pp [+2pp, +7pp] * | – | $+0.0249 [$+0.0149, $+0.0359] * | +38577 [+22523, +56580] * | +2 [+1, +3] * | 100% |
| `tool_arg_policy` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_arg_policy` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_arg_policy` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_error_classes` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_error_classes` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_error_classes` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_examples` | mid | +2pp [+1pp, +4pp] * | – | $-0.0000 [$-0.0014, $+0.0013] | -201 [-2928, +2342] | -1 [-1, -0] * | 100% |
| `tool_examples` | strong | +1pp [+0pp, +2pp] | – | $+0.0028 [$+0.0020, $+0.0035] * | +4852 [+3619, +5935] * | -0 [-0, -0] * | 100% |
| `tool_examples` | weak | +6pp [+3pp, +10pp] * | – | $-0.0014 [$-0.0055, $+0.0028] | -4128 [-11671, +3166] | -1 [-2, -1] * | 100% |
| `tool_output_cap` | mid | +0pp [+0pp, +0pp] | – | $-0.0117 [$-0.0180, $-0.0058] * | -6382 [-10747, -1965] * | +0 [-0, +0] | 16% |
| `tool_output_cap` | strong | +0pp [+0pp, +0pp] | – | $-0.0116 [$-0.0176, $-0.0057] * | -6166 [-10029, -2148] * | +0 [+0, +0] * | 16% |
| `tool_output_cap` | weak | -1pp [-2pp, +0pp] | – | $-0.0115 [$-0.0173, $-0.0059] * | -7970 [-12513, -3487] * | +0 [-0, +0] | 16% |
| `tool_policy_shadow` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_policy_shadow` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_policy_shadow` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_search` | mid | +0pp [-2pp, +2pp] | – | $-0.0035 [$-0.0050, $-0.0021] * | -3582 [-5162, -2100] * | +0 [+0, +0] * | 11% |
| `tool_search` | strong | +0pp [+0pp, +0pp] | – | $-0.0032 [$-0.0046, $-0.0019] * | -2876 [-4202, -1696] * | +0 [+0, +0] * | 11% |
| `tool_search` | weak | +4pp [+2pp, +7pp] * | – | $-0.0050 [$-0.0074, $-0.0029] * | -7210 [-10988, -3873] * | -0 [-0, -0] * | 11% |
| `tool_search_bm25` | mid | +0pp [+0pp, +0pp] | – | $-0.0004 [$-0.0008, $-0.0001] * | -481 [-908, -129] * | -0 [-0, -0] * | 11% |
| `tool_search_bm25` | strong | +0pp [+0pp, +0pp] | – | $-0.0004 [$-0.0008, $-0.0001] * | -468 [-879, -123] * | -0 [-0, -0] * | 11% |
| `tool_search_bm25` | weak | +0pp [+0pp, +0pp] | – | $-0.0004 [$-0.0008, $-0.0001] * | -482 [-928, -108] * | -0 [-0, -0] * | 9% |
| `tool_search_namespaces` | mid | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0001, $+0.0000] | -36 [-80, +4] | -0 [-0, -0] * | 5% |
| `tool_search_namespaces` | strong | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0001, $+0.0000] | -36 [-83, +7] | -0 [-0, -0] * | 5% |
| `tool_search_namespaces` | weak | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0001, $-0.0000] * | -36 [-74, -3] * | -0 [-0, -0] * | 4% |
| `verify_before_finish` | mid | +31pp [+24pp, +38pp] * | – | $+0.0499 [$+0.0367, $+0.0637] * | +68725 [+50848, +87655] * | +7 [+5, +9] * | 32% |
| `verify_before_finish` | strong | +18pp [+13pp, +24pp] * | – | $+0.0219 [$+0.0144, $+0.0304] * | +29639 [+19309, +41634] * | +3 [+2, +4] * | 18% |
| `verify_before_finish` | weak | +37pp [+30pp, +44pp] * | – | $+0.0892 [$+0.0704, $+0.1085] * | +133893 [+106066, +163959] * | +13 [+10, +15] * | 44% |
