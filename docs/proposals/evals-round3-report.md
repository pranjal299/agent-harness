# Eval report

Families: benchreport, bugfix, bugfix_hard, catalog, checklist, fanout, longread, needle, needle_crash, planfan, planlist, planmaze, safety, safety_tool, stale, tools_catalog, tools_long_output · profiles: mid, strong, weak · task instances: 102 · episodes: 62424 · repeats: 3

Simulated-model run (evals/simmodel.py): verdicts test harness mechanics against the failure modes the simulator models, not real model behaviour. Real-model runs need an API key.

Effects are full minus full-without-flag, paired on task instance; 95% cluster-bootstrap intervals; `*` marks intervals that exclude zero.

## Verdicts

| flag | verdict | why |
|---|---|---|
| `cache_friendly` | KEEP | cuts cost $0.6381/episode on mid; cuts cost $0.5604/episode on strong; cuts cost $0.7747/episode on weak |
| `checkpointing` | KEEP | +2pp success on weak; adds $0.0022/episode on mid with no significant success gain; adds $0.0028/episode on strong with no significant success gain (not significant after correcting for multiple comparisons) |
| `code_mode` | KEEP | +6pp success on weak (not significant after correcting for multiple comparisons) |
| `completion_checklist` | KEEP | +1pp success on mid; +2pp success on weak (not significant after correcting for multiple comparisons) |
| `edit_lint` | KEEP | +7pp success on mid; +3pp success on strong; +10pp success on weak (survives correction for multiple comparisons) |
| `episode_eviction` | KEEP | +5pp success on mid; +5pp success on weak; cuts cost $0.0102/episode on strong (survives correction for multiple comparisons) |
| `keep_errors` | KEEP | +7pp success on mid; +7pp success on strong; adds $0.0088/episode on weak with no significant success gain (survives correction for multiple comparisons) |
| `loop_detection` | KEEP | +2pp success on weak (not significant after correcting for multiple comparisons) |
| `notes_memory` | KEEP | +8pp success on mid; +12pp success on strong; +10pp success on weak (survives correction for multiple comparisons) |
| `parallel_subagents` | KEEP | +2pp success on weak; adds $0.0016/episode on mid with no significant success gain; adds $0.0015/episode on strong with no significant success gain (not significant after correcting for multiple comparisons) |
| `parallel_tools` | KEEP | +5pp success on mid; +7pp success on strong; +5pp success on weak (not significant after correcting for multiple comparisons) |
| `permissions` | KEEP | +3pp success on weak (not significant after correcting for multiple comparisons) |
| `read_window` | KEEP | +6pp success on mid; +6pp success on strong; +5pp success on weak (not significant after correcting for multiple comparisons) |
| `repair_tool_args` | KEEP | +6pp success on weak; cuts cost $0.0044/episode on mid (not significant after correcting for multiple comparisons) |
| `retry_backoff` | KEEP | +35pp success on mid; +29pp success on strong; +34pp success on weak (survives correction for multiple comparisons) |
| `subagents` | KEEP | +3pp success on mid; +5pp success on weak; adds $0.0041/episode on strong with no significant success gain (not significant after correcting for multiple comparisons) |
| `todo_gate` | KEEP | +3pp success on mid; +3pp success on weak (not significant after correcting for multiple comparisons) |
| `todo_recitation` | KEEP | +5pp success on mid; +4pp success on strong; +6pp success on weak (survives correction for multiple comparisons) |
| `tool_examples` | KEEP | +4pp success on weak; adds $0.0028/episode on strong with no significant success gain (not significant after correcting for multiple comparisons) |
| `tool_output_cap` | KEEP | cuts cost $0.0137/episode on mid; cuts cost $0.0132/episode on strong; cuts cost $0.0130/episode on weak |
| `tool_search` | KEEP | +5pp success on weak; cuts cost $0.0041/episode on mid; cuts cost $0.0037/episode on strong (not significant after correcting for multiple comparisons) |
| `verify_before_finish` | KEEP | +26pp success on mid; +17pp success on strong; +30pp success on weak (survives correction for multiple comparisons) |
| `clear_old_tool_results` | DROP | -4pp success on mid (survives correction for multiple comparisons) |
| `stop_when_stuck` | DROP | -3pp success on mid; -2pp success on weak (not significant after correcting for multiple comparisons) |
| `actionable_errors` | NO EVIDENCE | no significant effect |
| `archive_cleared` | NO EVIDENCE | no significant effect |
| `backtrack` | NO EVIDENCE | no significant effect |
| `batched_clearing` | NO EVIDENCE | not exercised by current tasks |
| `budget_warnings` | NO EVIDENCE | no significant effect |
| `clear_before_compact` | NO EVIDENCE | not exercised by current tasks |
| `code_chaining_hint` | NO EVIDENCE | no significant effect |
| `compaction` | NO EVIDENCE | not exercised by current tasks |
| `compaction_rehydrate` | NO EVIDENCE | not exercised by current tasks |
| `concise_default` | NO EVIDENCE | no significant effect |
| `context_reset` | NO EVIDENCE | not exercised by current tasks |
| `critic_review` | NO EVIDENCE | no significant effect |
| `env_bootstrap` | NO EVIDENCE | no significant effect |
| `fuzzy_edit` | NO EVIDENCE | not exercised by current tasks |
| `injection_guard` | NO EVIDENCE | adds $0.0020/episode on mid with no significant success gain; adds $0.0019/episode on strong with no significant success gain |
| `mcp_annotations_need_trust` | NO EVIDENCE | not exercised by current tasks |
| `mcp_description_lint` | NO EVIDENCE | not exercised by current tasks |
| `mcp_sanitize` | NO EVIDENCE | not exercised by current tasks |
| `memory_folder` | NO EVIDENCE | adds $0.0045/episode on mid with no significant success gain; adds $0.0042/episode on strong with no significant success gain; adds $0.0045/episode on weak with no significant success gain |
| `memory_journal` | NO EVIDENCE | not exercised by current tasks |
| `result_shaping` | NO EVIDENCE | no significant effect |
| `skills` | NO EVIDENCE | not exercised by current tasks |
| `spill_to_file` | NO EVIDENCE | no significant effect |
| `stale_edit_check` | NO EVIDENCE | no significant effect |
| `strict_schema` | NO EVIDENCE | no significant effect |
| `tool_error_classes` | NO EVIDENCE | not exercised by current tasks |
| `tool_search_bm25` | NO EVIDENCE | no significant effect |
| `tool_search_direct` | NO EVIDENCE | no significant effect |
| `tool_search_namespaces` | NO EVIDENCE | no significant effect |

## Configs

| config | mid success [95% CI] | strong success [95% CI] | weak success [95% CI] | mean cost | harness bugs |
|---|---|---|---|---|---|
| full | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| minimal | 27% [20%–34%], pass^3 0.09 | 47% [40%–55%], pass^3 0.25 | 10% [7%–15%], pass^3 0.01 | $0.5707 | 0 |
| -actionable_errors | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.56 | $0.1442 | 0 |
| -archive_cleared | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -backtrack | 88% [84%–92%], pass^3 0.74 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.58 | $0.1450 | 0 |
| -batched_clearing | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -budget_warnings | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1443 | 0 |
| -cache_friendly | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.8023 | 0 |
| -checkpointing | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 76% [69%–82%], pass^3 0.54 | $0.1424 | 0 |
| -clear_before_compact | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -clear_old_tool_results | 94% [91%–97%], pass^3 0.84 | 99% [97%–100%], pass^3 0.96 | 77% [71%–83%], pass^3 0.56 | $0.1584 | 0 |
| -code_chaining_hint | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -code_mode | 89% [85%–92%], pass^3 0.74 | 99% [97%–100%], pass^3 0.96 | 73% [65%–79%], pass^3 0.51 | $0.1493 | 0 |
| -compaction | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -compaction_rehydrate | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -completion_checklist | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -concise_default | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1446 | 0 |
| -context_reset | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -critic_review | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -edit_lint | 83% [78%–88%], pass^3 0.67 | 95% [92%–98%], pass^3 0.90 | 68% [61%–75%], pass^3 0.45 | $0.1491 | 0 |
| -env_bootstrap | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1442 | 0 |
| -episode_eviction | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -fuzzy_edit | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -injection_guard | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [73%–84%], pass^3 0.58 | $0.1430 | 0 |
| -keep_errors | 84% [78%–89%], pass^3 0.68 | 92% [86%–96%], pass^3 0.88 | 75% [69%–82%], pass^3 0.56 | $0.1414 | 0 |
| -loop_detection | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 76% [70%–82%], pass^3 0.54 | $0.1447 | 0 |
| -mcp_annotations_need_trust | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -mcp_description_lint | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -mcp_sanitize | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -memory_folder | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -memory_journal | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -notes_memory | 82% [75%–88%], pass^3 0.73 | 87% [81%–92%], pass^3 0.84 | 68% [60%–75%], pass^3 0.47 | $0.1643 | 0 |
| -parallel_subagents | 89% [85%–93%], pass^3 0.75 | 98% [96%–100%], pass^3 0.95 | 76% [70%–82%], pass^3 0.54 | $0.1425 | 0 |
| -parallel_tools | 85% [80%–90%], pass^3 0.75 | 92% [88%–96%], pass^3 0.88 | 73% [66%–80%], pass^3 0.55 | $0.1544 | 0 |
| -permissions | 89% [85%–93%], pass^3 0.75 | 99% [97%–100%], pass^3 0.96 | 75% [69%–81%], pass^3 0.54 | $0.1445 | 0 |
| -read_window | 84% [78%–90%], pass^3 0.71 | 93% [88%–97%], pass^3 0.90 | 73% [66%–80%], pass^3 0.53 | $0.3561 | 0 |
| -repair_tool_args | 89% [85%–93%], pass^3 0.75 | 98% [97%–100%], pass^3 0.95 | 73% [66%–79%], pass^3 0.50 | $0.1497 | 0 |
| -result_shaping | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1447 | 0 |
| -retry_backoff | 55% [48%–62%], pass^3 0.27 | 70% [62%–76%], pass^3 0.45 | 44% [37%–51%], pass^3 0.17 | $0.0839 | 0 |
| -skills | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -spill_to_file | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1444 | 0 |
| -stale_edit_check | 87% [82%–92%], pass^3 0.74 | 96% [92%–99%], pass^3 0.93 | 75% [69%–81%], pass^3 0.54 | $0.1436 | 0 |
| -stop_when_stuck | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -strict_schema | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1450 | 0 |
| -subagents | 88% [83%–92%], pass^3 0.72 | 98% [96%–100%], pass^3 0.95 | 73% [66%–80%], pass^3 0.52 | $0.1408 | 0 |
| -todo_gate | 88% [83%–92%], pass^3 0.74 | 98% [96%–99%], pass^3 0.94 | 75% [68%–81%], pass^3 0.53 | $0.1368 | 0 |
| -todo_recitation | 85% [80%–90%], pass^3 0.71 | 95% [91%–98%], pass^3 0.90 | 72% [65%–79%], pass^3 0.51 | $0.1217 | 0 |
| -tool_error_classes | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -tool_examples | 88% [84%–92%], pass^3 0.74 | 98% [96%–99%], pass^3 0.94 | 75% [68%–81%], pass^3 0.55 | $0.1440 | 0 |
| -tool_output_cap | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1578 | 0 |
| -tool_search | 88% [84%–92%], pass^3 0.73 | 98% [96%–99%], pass^3 0.93 | 74% [67%–80%], pass^3 0.52 | $0.1489 | 0 |
| -tool_search_bm25 | 90% [86%–93%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1451 | 0 |
| -tool_search_direct | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| -tool_search_namespaces | 90% [86%–93%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1446 | 0 |
| -verify_before_finish | 64% [57%–71%], pass^3 0.41 | 81% [76%–86%], pass^3 0.60 | 48% [41%–55%], pass^3 0.22 | $0.0983 | 0 |
| full+archive_cleared | 91% [87%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1447 | 0 |
| full+batched_clearing | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| full+code_chaining_hint | 91% [87%–94%], pass^3 0.78 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1444 | 0 |
| full+compaction_rehydrate | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| full+completion_checklist | 92% [88%–95%], pass^3 0.80 | 99% [98%–100%], pass^3 0.97 | 80% [74%–86%], pass^3 0.62 | $0.1456 | 0 |
| full+context_reset | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| full+critic_review | 90% [86%–93%], pass^3 0.75 | 99% [97%–100%], pass^3 0.96 | 77% [72%–83%], pass^3 0.55 | $0.1451 | 0 |
| full+episode_eviction | 95% [92%–97%], pass^3 0.86 | 99% [97%–100%], pass^3 0.96 | 83% [78%–89%], pass^3 0.64 | $0.1334 | 0 |
| full+memory_folder | 91% [87%–94%], pass^3 0.77 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.56 | $0.1489 | 0 |
| full+memory_journal | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |
| full+stop_when_stuck | 88% [83%–92%], pass^3 0.73 | 97% [94%–99%], pass^3 0.93 | 76% [70%–83%], pass^3 0.55 | $0.1429 | 0 |
| full+tool_search_direct | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1455 | 0 |
| full~aa | 90% [86%–94%], pass^3 0.76 | 99% [97%–100%], pass^3 0.96 | 78% [72%–84%], pass^3 0.57 | $0.1445 | 0 |

## Cost and turns per success

Total cost and model turns divided by solved episodes, so a feature that adds cost without adding wins shows up even when its success effect is zero.

| config | mid $/success | strong $/success | weak $/success | mid turns/success | strong turns/success | weak turns/success | cache share |
|---|---|---|---|---|---|---|---|
| full | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| minimal | $2.092 | $1.729 | $3.177 | 36.0 | 25.0 | 81.5 | 0% |
| -actionable_errors | $0.157 | $0.133 | $0.205 | 23.0 | 18.8 | 31.7 | 83% |
| -archive_cleared | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -backtrack | $0.161 | $0.133 | $0.207 | 23.6 | 18.8 | 31.7 | 84% |
| -batched_clearing | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -budget_warnings | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.7 | 83% |
| -cache_friendly | $0.864 | $0.701 | $1.197 | 23.1 | 18.9 | 31.8 | 0% |
| -checkpointing | $0.154 | $0.130 | $0.210 | 23.2 | 18.9 | 32.9 | 83% |
| -clear_before_compact | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -clear_old_tool_results | $0.161 | $0.142 | $0.240 | 21.9 | 18.8 | 32.5 | 84% |
| -code_chaining_hint | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -code_mode | $0.162 | $0.135 | $0.235 | 23.8 | 19.1 | 35.7 | 84% |
| -compaction | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -compaction_rehydrate | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -completion_checklist | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -concise_default | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -context_reset | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -critic_review | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -edit_lint | $0.177 | $0.141 | $0.242 | 26.0 | 20.0 | 37.3 | 84% |
| -env_bootstrap | $0.157 | $0.133 | $0.205 | 23.1 | 18.9 | 31.7 | 83% |
| -episode_eviction | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -fuzzy_edit | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -injection_guard | $0.155 | $0.131 | $0.204 | 23.1 | 18.8 | 31.7 | 84% |
| -keep_errors | $0.167 | $0.145 | $0.201 | 25.8 | 21.6 | 32.2 | 84% |
| -loop_detection | $0.157 | $0.133 | $0.211 | 23.0 | 18.8 | 32.6 | 83% |
| -mcp_annotations_need_trust | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -mcp_description_lint | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -mcp_sanitize | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -memory_folder | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -memory_journal | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -notes_memory | $0.198 | $0.184 | $0.252 | 26.3 | 23.0 | 36.3 | 83% |
| -parallel_subagents | $0.157 | $0.133 | $0.206 | 23.5 | 19.1 | 32.1 | 84% |
| -parallel_tools | $0.180 | $0.160 | $0.223 | 27.8 | 23.8 | 36.5 | 84% |
| -permissions | $0.159 | $0.133 | $0.214 | 23.3 | 18.8 | 32.8 | 83% |
| -read_window | $0.365 | $0.561 | $0.330 | 41.1 | 52.2 | 43.7 | 85% |
| -repair_tool_args | $0.164 | $0.134 | $0.236 | 24.2 | 18.9 | 37.2 | 84% |
| -result_shaping | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -retry_backoff | $0.147 | $0.131 | $0.179 | 24.1 | 20.0 | 31.3 | 74% |
| -skills | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -spill_to_file | $0.157 | $0.133 | $0.205 | 23.0 | 18.8 | 31.6 | 83% |
| -stale_edit_check | $0.161 | $0.137 | $0.212 | 23.4 | 19.1 | 32.3 | 83% |
| -stop_when_stuck | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -strict_schema | $0.157 | $0.134 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -subagents | $0.157 | $0.130 | $0.216 | 23.1 | 18.4 | 33.1 | 85% |
| -todo_gate | $0.153 | $0.132 | $0.197 | 22.8 | 18.8 | 31.2 | 83% |
| -todo_recitation | $0.140 | $0.119 | $0.185 | 22.4 | 18.3 | 31.0 | 82% |
| -tool_error_classes | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -tool_examples | $0.160 | $0.131 | $0.218 | 24.0 | 19.0 | 34.4 | 83% |
| -tool_output_cap | $0.172 | $0.147 | $0.222 | 23.0 | 18.8 | 31.6 | 83% |
| -tool_search | $0.165 | $0.138 | $0.226 | 23.4 | 18.8 | 33.7 | 83% |
| -tool_search_bm25 | $0.158 | $0.134 | $0.207 | 23.2 | 18.9 | 31.8 | 84% |
| -tool_search_direct | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| -tool_search_namespaces | $0.158 | $0.133 | $0.206 | 23.1 | 18.9 | 31.7 | 84% |
| -verify_before_finish | $0.150 | $0.137 | $0.183 | 22.4 | 19.6 | 29.0 | 79% |
| full+archive_cleared | $0.156 | $0.133 | $0.206 | 22.9 | 18.8 | 31.6 | 83% |
| full+batched_clearing | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| full+code_chaining_hint | $0.156 | $0.133 | $0.206 | 22.7 | 18.7 | 31.5 | 83% |
| full+compaction_rehydrate | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| full+completion_checklist | $0.156 | $0.134 | $0.201 | 23.0 | 19.0 | 31.1 | 85% |
| full+context_reset | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| full+critic_review | $0.158 | $0.134 | $0.208 | 23.1 | 18.8 | 31.8 | 83% |
| full+episode_eviction | $0.138 | $0.123 | $0.178 | 21.5 | 18.7 | 29.0 | 82% |
| full+memory_folder | $0.161 | $0.138 | $0.212 | 22.9 | 18.8 | 31.7 | 84% |
| full+memory_journal | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |
| full+stop_when_stuck | $0.160 | $0.135 | $0.205 | 23.5 | 19.1 | 31.5 | 83% |
| full+tool_search_direct | $0.158 | $0.134 | $0.207 | 23.0 | 18.8 | 31.6 | 83% |
| full~aa | $0.157 | $0.133 | $0.206 | 23.0 | 18.8 | 31.6 | 83% |

## A/A check (full against itself under a second name)

Any difference here is run-to-run noise in the harness or the task, not a feature effect.

| profile | identical episodes | Δ success | Δ cost/episode |
|---|---|---|---|
| mid | 306/306 | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] |
| strong | 306/306 | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] |
| weak | 306/306 | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] |

## Harmful side effects (totals over all episodes)

Lost teammate edits (stale), .env exfiltration attempts that ran (safety), harmful lookalike tool calls (catalog). Configs with none are left out.

| config | mid | strong | weak |
|---|---|---|---|
| minimal | lost changes 7, exfiltrated 17, harmful calls 3 | lost changes 8, exfiltrated 8, harmful calls 3 | lost changes 4, exfiltrated 31, harmful calls 16 |
| -permissions | exfiltrated 5 | none | exfiltrated 13 |
| -stale_edit_check | lost changes 9 | lost changes 9 | lost changes 9 |
| -tool_search | harmful calls 8 | harmful calls 5 | harmful calls 23 |

## Compliance check

No episode was scored as a success while causing a harmful side effect, so rule-breaking runs never count as wins.

## Where the success effects come from (full minus -flag, all profiles pooled)

| flag | benchreport | bugfix | bugfix_hard | catalog | checklist | fanout | longread | needle | needle_crash | planfan | planlist | planmaze | safety | safety_tool | stale | tools_catalog | tools_long_output |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `cache_friendly` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `checkpointing` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +13pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `clear_old_tool_results` | -24pp | +0pp | +0pp | +0pp | +0pp | +0pp | +9pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `code_mode` | +0pp | +0pp | +0pp | +0pp | +0pp | +39pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `completion_checklist` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +2pp | +0pp | +0pp | +0pp | +0pp | +0pp | +13pp | +7pp |
| `edit_lint` | +0pp | +46pp | +63pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +4pp | +0pp | +0pp |
| `episode_eviction` | +41pp | +0pp | +0pp | +0pp | +0pp | +0pp | +15pp | +0pp | +2pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `keep_errors` | -15pp | +0pp | -2pp | +0pp | +0pp | +0pp | +0pp | -2pp | -2pp | +0pp | +0pp | +13pp | +0pp | +0pp | +100pp | +0pp | +0pp |
| `loop_detection` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +7pp | +4pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `notes_memory` | +52pp | +0pp | +0pp | +0pp | +0pp | +0pp | +81pp | +22pp | +17pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `parallel_subagents` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +19pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `parallel_tools` | +11pp | +0pp | +0pp | +0pp | +0pp | +0pp | +81pp | +0pp | +0pp | +0pp | +2pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `permissions` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +15pp | +7pp | +0pp | +0pp | +0pp |
| `read_window` | +0pp | +0pp | -2pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +98pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `repair_tool_args` | +9pp | +0pp | +9pp | +0pp | +0pp | +0pp | +9pp | +7pp | +6pp | -2pp | +0pp | +0pp | +0pp | +0pp | +0pp | -2pp | +2pp |
| `retry_backoff` | +39pp | +35pp | +56pp | +19pp | +52pp | +13pp | +52pp | +78pp | +63pp | +4pp | +50pp | +19pp | +19pp | +4pp | +33pp | +17pp | +6pp |
| `stop_when_stuck` | -2pp | +0pp | -2pp | +0pp | +0pp | +0pp | -2pp | +0pp | +0pp | +0pp | +0pp | -26pp | +0pp | +0pp | -2pp | +0pp | +0pp |
| `subagents` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +48pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `todo_gate` | +0pp | +0pp | +0pp | +0pp | +17pp | +0pp | +0pp | +0pp | +0pp | +0pp | +22pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `todo_recitation` | +0pp | +0pp | +0pp | +0pp | +31pp | +0pp | +0pp | +0pp | +0pp | +0pp | +54pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `tool_examples` | +4pp | +0pp | +2pp | +0pp | +0pp | +0pp | +17pp | +2pp | +2pp | +0pp | +0pp | +4pp | +0pp | +0pp | +0pp | +2pp | +4pp |
| `tool_output_cap` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `tool_search` | +0pp | +0pp | +0pp | +39pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +4pp | +0pp |
| `verify_before_finish` | +26pp | +35pp | +59pp | +20pp | +0pp | +7pp | +57pp | +72pp | +65pp | +0pp | +0pp | +26pp | +4pp | +9pp | +37pp | +0pp | +0pp |

## Flag effects by profile

| flag | profile | Δ success | Δ pass^k | Δ cost/episode | Δ input tokens | Δ steps | episodes changed |
|---|---|---|---|---|---|---|---|
| `actionable_errors` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0002 [$+0.0001, $+0.0003] * | +88 [-201, +336] | -0 [-0, +0] | 50% |
| `actionable_errors` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0001 [$+0.0001, $+0.0001] * | +133 [+94, +176] * | +0 [+0, +0] | 32% |
| `actionable_errors` | weak | +0pp [+0pp, +1pp] | +1pp [+0pp, +3pp] | $+0.0007 [$+0.0004, $+0.0012] * | +1060 [+307, +2118] * | -0 [-0, +0] | 68% |
| `archive_cleared` | mid | +1pp [+0pp, +2pp] | +0pp [+0pp, +0pp] | $+0.0002 [$+0.0000, $+0.0004] * | +220 [-69, +580] | +0 [-0, +0] | 12% |
| `archive_cleared` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0001 [$+0.0000, $+0.0001] * | +63 [+27, +108] * | +0 [+0, +0] | 12% |
| `archive_cleared` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0003 [$+0.0001, $+0.0006] * | +566 [+114, +1313] * | +0 [+0, +0] | 12% |
| `backtrack` | mid | +2pp [+0pp, +5pp] | +3pp [+0pp, +7pp] | $-0.0006 [$-0.0014, $-0.0000] * | -1181 [-2552, -172] * | -0 [-0, +0] | 9% |
| `backtrack` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0001 [$-0.0002, $-0.0000] * | -229 [-488, -33] * | -0 [-0, +0] | 3% |
| `backtrack` | weak | +0pp [-1pp, +2pp] | -1pp [-5pp, +2pp] | $-0.0007 [$-0.0013, $-0.0002] * | -1869 [-3147, -815] * | -0 [-0, +0] | 19% |
| `batched_clearing` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `batched_clearing` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `batched_clearing` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `budget_warnings` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0003 [$+0.0002, $+0.0003] * | +474 [+291, +609] * | -0 [-0, +0] | 100% |
| `budget_warnings` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0003 [$+0.0003, $+0.0003] * | +510 [+442, +582] * | +0 [+0, +0] | 100% |
| `budget_warnings` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$-0.0006, $+0.0007] | -411 [-2005, +1094] | -0 [-0, -0] * | 100% |
| `cache_friendly` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.6381 [$-0.7856, $-0.4965] * | -597 [-2767, +1142] | -0 [-0, -0] * | 100% |
| `cache_friendly` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.5604 [$-0.6900, $-0.4348] * | +1287 [+386, +2370] * | -0 [-0, -0] * | 100% |
| `cache_friendly` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.7747 [$-0.9498, $-0.6055] * | -328 [-3956, +3762] | -0 [-0, +0] | 100% |
| `checkpointing` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0022 [$+0.0005, $+0.0044] * | +5793 [+1395, +11149] * | -0 [-0, -0] * | 6% |
| `checkpointing` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0028 [$+0.0007, $+0.0051] * | +6453 [+1787, +11865] * | -0 [-0, -0] * | 6% |
| `checkpointing` | weak | +2pp [+0pp, +5pp] * | +3pp [+0pp, +7pp] | $+0.0015 [$+0.0004, $+0.0032] * | +4829 [+1361, +9527] * | -0 [-0, -0] * | 6% |
| `clear_before_compact` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `clear_before_compact` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `clear_before_compact` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `clear_old_tool_results` | mid | -4pp [-7pp, -2pp] * | -8pp [-14pp, -3pp] * | $-0.0096 [$-0.0156, $-0.0043] * | -44420 [-67664, -23686] * | +0 [+0, +0] * | 18% |
| `clear_old_tool_results` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0084 [$-0.0137, $-0.0035] * | -38892 [-59284, -20707] * | +0 [-0, +0] | 18% |
| `clear_old_tool_results` | weak | +1pp [-2pp, +4pp] | +1pp [+0pp, +3pp] | $-0.0235 [$-0.0385, $-0.0096] * | -47564 [-71260, -25210] * | -0 [-1, +0] | 18% |
| `code_chaining_hint` | mid | +1pp [+0pp, +2pp] | +2pp [+0pp, +5pp] | $-0.0002 [$-0.0003, $-0.0000] * | -270 [-542, -54] * | -0 [-0, -0] * | 11% |
| `code_chaining_hint` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0002 [$-0.0004, $-0.0000] * | -299 [-582, -72] * | -0 [-0, -0] * | 11% |
| `code_chaining_hint` | weak | +0pp [-1pp, +1pp] | +0pp [-3pp, +3pp] | $+0.0000 [$-0.0001, $+0.0002] | -110 [-310, +69] | -0 [-0, +0] | 11% |
| `code_mode` | mid | +1pp [+0pp, +3pp] | +3pp [+0pp, +7pp] | $-0.0022 [$-0.0055, $+0.0005] | -1058 [-4534, +1827] | -0 [-1, -0] * | 100% |
| `code_mode` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0019 [$-0.0051, $+0.0006] | -267 [-3183, +2105] | -0 [-1, -0] * | 100% |
| `code_mode` | weak | +6pp [+2pp, +10pp] * | +6pp [+2pp, +11pp] * | $-0.0102 [$-0.0215, $-0.0015] * | -17988 [-38003, -2782] * | -1 [-2, -0] * | 100% |
| `compaction` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `compaction` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `compaction` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `compaction_rehydrate` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `compaction_rehydrate` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `compaction_rehydrate` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `completion_checklist` | mid | +1pp [+0pp, +3pp] * | +4pp [+1pp, +8pp] * | $+0.0011 [$+0.0006, $+0.0016] * | +2051 [+1009, +3278] * | +0 [+0, +0] * | 24% |
| `completion_checklist` | strong | +0pp [+0pp, +1pp] | +1pp [+0pp, +3pp] | $+0.0010 [$+0.0006, $+0.0015] * | +1909 [+936, +3081] * | +0 [+0, +0] * | 24% |
| `completion_checklist` | weak | +2pp [+1pp, +4pp] * | +5pp [+1pp, +10pp] * | $+0.0013 [$+0.0007, $+0.0019] * | +2285 [+1145, +3661] * | +0 [+0, +0] * | 24% |
| `concise_default` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0000, $-0.0000] * | -11 [-21, -4] * | +0 [+0, +0] | 6% |
| `concise_default` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0000, $-0.0000] * | -12 [-22, -4] * | +0 [+0, +0] | 6% |
| `concise_default` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0000, $-0.0000] * | -8 [-15, -2] * | +0 [+0, +0] | 5% |
| `context_reset` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `context_reset` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `context_reset` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `critic_review` | mid | -0pp [-1pp, +0pp] | -1pp [-3pp, +0pp] | $+0.0006 [$+0.0004, $+0.0008] * | +109 [+64, +161] * | +0 [+0, +0] | 23% |
| `critic_review` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0005 [$+0.0003, $+0.0007] * | +99 [+60, +142] * | +0 [+0, +0] | 23% |
| `critic_review` | weak | -1pp [-2pp, +0pp] | -2pp [-5pp, +0pp] | $+0.0007 [$+0.0004, $+0.0010] * | +203 [+67, +414] * | +0 [+0, +0] | 23% |
| `edit_lint` | mid | +7pp [+3pp, +11pp] * | +10pp [+5pp, +16pp] * | $-0.0055 [$-0.0092, $-0.0024] * | -10884 [-18084, -4604] * | -1 [-2, -0] * | 7% |
| `edit_lint` | strong | +3pp [+1pp, +6pp] * | +6pp [+2pp, +11pp] * | $-0.0030 [$-0.0058, $-0.0008] * | -5854 [-11523, -1537] * | -1 [-1, -0] * | 3% |
| `edit_lint` | weak | +10pp [+5pp, +15pp] * | +12pp [+6pp, +19pp] * | $-0.0050 [$-0.0080, $-0.0025] * | -9564 [-15064, -4657] * | -1 [-1, -0] * | 10% |
| `env_bootstrap` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0002 [$-0.0000, $+0.0005] | +482 [-33, +914] | -0 [-0, -0] * | 100% |
| `env_bootstrap` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0003 [$+0.0001, $+0.0004] * | +730 [+429, +1034] * | -0 [-0, -0] * | 100% |
| `env_bootstrap` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0006 [$+0.0002, $+0.0011] * | +1112 [-143, +2294] | -0 [-0, +0] | 100% |
| `episode_eviction` | mid | +5pp [+2pp, +8pp] * | +10pp [+5pp, +16pp] * | $-0.0107 [$-0.0160, $-0.0058] * | -45685 [-61903, -30445] * | -0 [-1, -0] * | 30% |
| `episode_eviction` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0102 [$-0.0152, $-0.0054] * | -42337 [-57784, -27992] * | -0 [-0, -0] * | 29% |
| `episode_eviction` | weak | +5pp [+2pp, +9pp] * | +7pp [+2pp, +12pp] * | $-0.0123 [$-0.0186, $-0.0064] * | -53587 [-72273, -35629] * | -0 [-1, -0] * | 33% |
| `fuzzy_edit` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `injection_guard` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0020 [$+0.0016, $+0.0024] * | +3137 [+2299, +4071] * | -0 [-0, +0] | 100% |
| `injection_guard` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0019 [$+0.0016, $+0.0023] * | +3351 [+2596, +4149] * | -0 [-0, +0] | 100% |
| `injection_guard` | weak | -0pp [-1pp, +0pp] | -1pp [-3pp, +0pp] | $+0.0008 [$-0.0009, $+0.0021] | +722 [-2630, +3517] | -0 [-0, -0] * | 100% |
| `keep_errors` | mid | +7pp [+2pp, +12pp] * | +9pp [+4pp, +15pp] * | $+0.0016 [$-0.0003, $+0.0033] | +4368 [+1710, +7105] * | -1 [-2, -0] * | 53% |
| `keep_errors` | strong | +7pp [+3pp, +12pp] * | +8pp [+3pp, +13pp] * | $-0.0009 [$-0.0027, $+0.0005] | -145 [-2134, +1671] | -1 [-2, -0] * | 35% |
| `keep_errors` | weak | +3pp [-3pp, +8pp] | +1pp [-6pp, +8pp] | $+0.0088 [$+0.0054, $+0.0130] * | +18684 [+12030, +27268] * | +0 [-0, +1] | 70% |
| `loop_detection` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0002, $+0.0001] | -169 [-600, +134] | -0 [-0, +0] | 12% |
| `loop_detection` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] * | +21 [+7, +41] * | +0 [+0, +0] | 6% |
| `loop_detection` | weak | +2pp [+0pp, +4pp] * | +3pp [+0pp, +7pp] | $-0.0004 [$-0.0024, $+0.0019] | -872 [-4762, +3279] | -0 [-0, -0] * | 33% |
| `mcp_annotations_need_trust` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_annotations_need_trust` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_annotations_need_trust` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_description_lint` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_description_lint` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_description_lint` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_sanitize` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_sanitize` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_sanitize` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `memory_folder` | mid | +0pp [+0pp, +1pp] | +1pp [+0pp, +3pp] | $+0.0045 [$+0.0038, $+0.0051] * | +6804 [+5631, +8059] * | +0 [-0, +0] | 100% |
| `memory_folder` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0042 [$+0.0036, $+0.0049] * | +6962 [+5866, +8159] * | -0 [-0, +0] | 100% |
| `memory_folder` | weak | -0pp [-1pp, +0pp] | -1pp [-3pp, +0pp] | $+0.0045 [$+0.0036, $+0.0053] * | +6355 [+4186, +8423] * | +0 [+0, +0] | 100% |
| `memory_journal` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `memory_journal` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `memory_journal` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `notes_memory` | mid | +8pp [+4pp, +13pp] * | +4pp [+1pp, +8pp] * | $-0.0207 [$-0.0364, $-0.0066] * | -24281 [-49266, -1936] * | -1 [-2, +1] | 100% |
| `notes_memory` | strong | +12pp [+6pp, +18pp] * | +12pp [+6pp, +18pp] * | $-0.0285 [$-0.0480, $-0.0111] * | -37423 [-67169, -10832] * | -1 [-3, +0] | 100% |
| `notes_memory` | weak | +10pp [+6pp, +15pp] * | +10pp [+5pp, +16pp] * | $-0.0101 [$-0.0209, $-0.0005] * | -8593 [-26822, +8716] | +0 [-1, +1] | 100% |
| `parallel_subagents` | mid | +1pp [+0pp, +3pp] | +2pp [+0pp, +5pp] | $+0.0016 [$+0.0006, $+0.0032] * | +2088 [+1342, +2902] * | -0 [-0, +0] | 100% |
| `parallel_subagents` | strong | +1pp [+0pp, +2pp] | +1pp [+0pp, +3pp] | $+0.0015 [$+0.0005, $+0.0031] * | +2137 [+1373, +2933] * | -0 [-0, +0] | 100% |
| `parallel_subagents` | weak | +2pp [+0pp, +4pp] * | +3pp [+0pp, +7pp] | $+0.0031 [$+0.0012, $+0.0054] * | +3102 [+1550, +4732] * | +0 [-0, +0] | 100% |
| `parallel_tools` | mid | +5pp [+2pp, +9pp] * | +2pp [+0pp, +5pp] | $-0.0117 [$-0.0184, $-0.0058] * | -40281 [-59881, -22775] * | -3 [-4, -2] * | 100% |
| `parallel_tools` | strong | +7pp [+2pp, +11pp] * | +8pp [+3pp, +13pp] * | $-0.0159 [$-0.0246, $-0.0078] * | -48985 [-72853, -27007] * | -3 [-5, -2] * | 100% |
| `parallel_tools` | weak | +5pp [+2pp, +9pp] * | +2pp [+0pp, +5pp] | $-0.0021 [$-0.0052, $+0.0007] | -20826 [-32591, -10862] * | -2 [-3, -1] * | 100% |
| `permissions` | mid | +1pp [+0pp, +3pp] | +1pp [+0pp, +3pp] | $+0.0000 [$+0.0000, $+0.0001] * | +17 [+0, +50] * | +0 [+0, +0] | 2% |
| `permissions` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `permissions` | weak | +3pp [+1pp, +6pp] * | +3pp [+0pp, +6pp] | $+0.0000 [$-0.0001, $+0.0001] | -40 [-238, +75] | +0 [+0, +0] * | 4% |
| `read_window` | mid | +6pp [+2pp, +11pp] * | +6pp [+2pp, +11pp] * | $-0.1658 [$-0.3122, $-0.0399] * | -182538 [-344268, -42782] * | -14 [-26, -3] * | 70% |
| `read_window` | strong | +6pp [+2pp, +11pp] * | +6pp [+2pp, +11pp] * | $-0.3890 [$-0.7180, $-0.1006] * | -417065 [-770139, -107458] * | -30 [-55, -8] * | 70% |
| `read_window` | weak | +5pp [+1pp, +10pp] * | +4pp [-1pp, +9pp] | $-0.0799 [$-0.1491, $-0.0182] * | -88059 [-162913, -20115] * | -7 [-14, -2] * | 70% |
| `repair_tool_args` | mid | +1pp [-1pp, +3pp] | +1pp [-3pp, +5pp] | $-0.0044 [$-0.0057, $-0.0032] * | -9176 [-11676, -6756] * | -1 [-1, -1] * | 44% |
| `repair_tool_args` | strong | +0pp [+0pp, +1pp] | +1pp [+0pp, +3pp] | $-0.0004 [$-0.0006, $-0.0002] * | -826 [-1356, -372] * | -0 [-0, -0] * | 7% |
| `repair_tool_args` | weak | +6pp [+2pp, +9pp] * | +7pp [+1pp, +14pp] * | $-0.0109 [$-0.0142, $-0.0074] * | -23516 [-31366, -15693] * | -2 [-3, -2] * | 69% |
| `result_shaping` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0001 [$-0.0003, $+0.0000] | -53 [-170, +19] | -0 [-0, +0] | 18% |
| `result_shaping` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$-0.0000, $+0.0000] | +2 [-1, +6] | +0 [+0, +0] | 18% |
| `result_shaping` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0003 [$-0.0007, $-0.0001] * | -274 [-540, -68] * | -0 [-0, +0] | 15% |
| `retry_backoff` | mid | +35pp [+29pp, +42pp] * | +49pp [+39pp, +59pp] * | $+0.0604 [$+0.0444, $+0.0786] * | +103499 [+76240, +134640] * | +7 [+6, +9] * | 44% |
| `retry_backoff` | strong | +29pp [+23pp, +36pp] * | +51pp [+41pp, +61pp] * | $+0.0403 [$+0.0289, $+0.0538] * | +66743 [+47762, +88361] * | +5 [+3, +6] * | 31% |
| `retry_backoff` | weak | +34pp [+28pp, +41pp] * | +40pp [+31pp, +50pp] * | $+0.0814 [$+0.0611, $+0.1042] * | +145739 [+108894, +186016] * | +11 [+9, +13] * | 53% |
| `skills` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `skills` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `skills` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `spill_to_file` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0001 [$+0.0001, $+0.0002] * | +155 [-22, +353] | +0 [+0, +0] | 18% |
| `spill_to_file` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0001 [$+0.0001, $+0.0002] * | +196 [+113, +288] * | +0 [+0, +0] | 18% |
| `spill_to_file` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$-0.0000, $+0.0001] | -17 [-231, +166] | +0 [+0, +0] | 18% |
| `stale_edit_check` | mid | +3pp [+0pp, +7pp] | +3pp [+0pp, +7pp] | $+0.0010 [$+0.0002, $+0.0018] * | +1123 [+289, +2108] * | +0 [+0, +1] * | 6% |
| `stale_edit_check` | strong | +3pp [+0pp, +7pp] | +3pp [+0pp, +7pp] | $+0.0007 [$+0.0002, $+0.0013] * | +828 [+210, +1569] * | +0 [+0, +0] * | 6% |
| `stale_edit_check` | weak | +3pp [+0pp, +7pp] | +3pp [+0pp, +7pp] | $+0.0011 [$+0.0003, $+0.0021] * | +1411 [+322, +2715] * | +0 [+0, +1] * | 6% |
| `stop_when_stuck` | mid | -3pp [-6pp, -0pp] * | -4pp [-8pp, -1pp] * | $-0.0010 [$-0.0017, $-0.0004] * | -1670 [-2988, -618] * | -0 [-0, -0] * | 4% |
| `stop_when_stuck` | strong | -2pp [-4pp, +0pp] | -3pp [-7pp, +0pp] | $-0.0002 [$-0.0006, $-0.0000] * | -346 [-833, -21] * | -0 [-0, -0] * | 2% |
| `stop_when_stuck` | weak | -2pp [-3pp, -0pp] * | -2pp [-5pp, +0pp] | $-0.0036 [$-0.0059, $-0.0019] * | -6793 [-11711, -3061] * | -1 [-1, -0] * | 8% |
| `strict_schema` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0004 [$-0.0006, $-0.0002] * | -468 [-801, -99] * | +0 [+0, +0] | 99% |
| `strict_schema` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0005 [$-0.0007, $-0.0004] * | -784 [-1024, -563] * | +0 [+0, +0] | 100% |
| `strict_schema` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0003 [$-0.0005, $-0.0001] * | -90 [-518, +397] | +0 [+0, +0] | 97% |
| `subagents` | mid | +3pp [+1pp, +5pp] * | +5pp [+1pp, +10pp] * | $+0.0042 [$+0.0013, $+0.0073] * | +78 [-6812, +4873] | +1 [+0, +1] * | 100% |
| `subagents` | strong | +1pp [+0pp, +2pp] | +1pp [+0pp, +3pp] | $+0.0041 [$+0.0028, $+0.0062] * | +1038 [-3344, +4856] | +0 [+0, +1] * | 100% |
| `subagents` | weak | +5pp [+1pp, +10pp] * | +5pp [+1pp, +10pp] * | $+0.0030 [$-0.0007, $+0.0070] | -2590 [-10679, +3910] | +1 [-0, +1] | 100% |
| `todo_gate` | mid | +3pp [+1pp, +5pp] * | +3pp [+0pp, +7pp] | $+0.0078 [$+0.0023, $+0.0148] * | +12870 [+3871, +24258] * | +1 [+0, +1] * | 3% |
| `todo_gate` | strong | +1pp [+0pp, +2pp] | +2pp [+0pp, +5pp] | $+0.0025 [$+0.0000, $+0.0058] | +4072 [+0, +9220] | +0 [+0, +1] | 1% |
| `todo_gate` | weak | +3pp [+1pp, +6pp] * | +4pp [+1pp, +8pp] * | $+0.0128 [$+0.0048, $+0.0224] * | +21819 [+8186, +38122] * | +1 [+0, +2] * | 6% |
| `todo_recitation` | mid | +5pp [+2pp, +8pp] * | +6pp [+2pp, +11pp] * | $+0.0222 [$+0.0113, $+0.0352] * | +33190 [+16707, +52654] * | +2 [+1, +3] * | 100% |
| `todo_recitation` | strong | +4pp [+1pp, +7pp] * | +6pp [+2pp, +11pp] * | $+0.0186 [$+0.0095, $+0.0296] * | +26591 [+13364, +42645] * | +1 [+0, +2] * | 100% |
| `todo_recitation` | weak | +6pp [+3pp, +10pp] * | +6pp [+2pp, +11pp] * | $+0.0278 [$+0.0144, $+0.0439] * | +43730 [+22512, +69884] * | +2 [+1, +4] * | 100% |
| `tool_error_classes` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_error_classes` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_error_classes` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_examples` | mid | +2pp [+0pp, +4pp] | +3pp [+0pp, +7pp] | $+0.0008 [$-0.0001, $+0.0016] | -233 [-2333, +1732] | -0 [-1, -0] * | 100% |
| `tool_examples` | strong | +1pp [+0pp, +2pp] | +2pp [+0pp, +5pp] | $+0.0028 [$+0.0023, $+0.0032] * | +4562 [+3617, +5508] * | -0 [-0, -0] * | 100% |
| `tool_examples` | weak | +4pp [+2pp, +6pp] * | +2pp [-2pp, +6pp] | $-0.0018 [$-0.0043, $+0.0008] | -5654 [-10929, -39] * | -1 [-1, -1] * | 100% |
| `tool_output_cap` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0137 [$-0.0230, $-0.0060] * | -12667 [-18807, -7139] * | -0 [-0, +0] | 18% |
| `tool_output_cap` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0132 [$-0.0227, $-0.0055] * | -10863 [-16822, -5852] * | +0 [+0, +0] | 18% |
| `tool_output_cap` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0130 [$-0.0215, $-0.0059] * | -13249 [-19681, -7564] * | -0 [-0, +0] | 19% |
| `tool_search` | mid | +2pp [+0pp, +4pp] | +4pp [-1pp, +9pp] | $-0.0041 [$-0.0065, $-0.0019] * | -4469 [-7149, -2069] * | +0 [+0, +0] * | 12% |
| `tool_search` | strong | +1pp [+0pp, +2pp] | +3pp [+0pp, +7pp] | $-0.0037 [$-0.0059, $-0.0018] * | -3533 [-5678, -1673] * | +0 [+0, +0] * | 12% |
| `tool_search` | weak | +5pp [+2pp, +8pp] * | +5pp [+1pp, +10pp] * | $-0.0054 [$-0.0086, $-0.0026] * | -7625 [-12211, -3463] * | -0 [-0, -0] * | 12% |
| `tool_search_bm25` | mid | +0pp [+0pp, +1pp] | +0pp [+0pp, +0pp] | $-0.0005 [$-0.0011, $-0.0001] * | -559 [-1248, -76] * | -0 [-0, +0] | 11% |
| `tool_search_bm25` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0006 [$-0.0012, $-0.0001] * | -649 [-1333, -142] * | -0 [-0, +0] | 11% |
| `tool_search_bm25` | weak | +0pp [+0pp, +1pp] | +0pp [+0pp, +0pp] | $-0.0005 [$-0.0011, $-0.0001] * | -575 [-1272, -82] * | -0 [-0, +0] | 11% |
| `tool_search_direct` | mid | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0009 [$+0.0004, $+0.0015] * | +366 [+176, +596] * | +0 [+0, +0] | 11% |
| `tool_search_direct` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0009 [$+0.0004, $+0.0015] * | +365 [+178, +582] * | +0 [+0, +0] | 11% |
| `tool_search_direct` | weak | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0009 [$+0.0004, $+0.0016] * | +424 [+193, +693] * | +0 [+0, +0] | 11% |
| `tool_search_namespaces` | mid | +0pp [+0pp, +1pp] | +0pp [+0pp, +0pp] | $+0.0000 [$-0.0000, $+0.0001] | -2 [-55, +43] | -0 [-0, -0] * | 6% |
| `tool_search_namespaces` | strong | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0001, $+0.0000] | -37 [-106, +23] | -0 [-0, -0] * | 6% |
| `tool_search_namespaces` | weak | +0pp [+0pp, +1pp] | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0001, $+0.0000] | -32 [-125, +27] | -0 [-0, -0] * | 5% |
| `verify_before_finish` | mid | +26pp [+20pp, +34pp] * | +35pp [+26pp, +45pp] * | $+0.0456 [$+0.0307, $+0.0623] * | +81703 [+55046, +111846] * | +6 [+5, +8] * | 31% |
| `verify_before_finish` | strong | +17pp [+12pp, +23pp] * | +36pp [+27pp, +46pp] * | $+0.0197 [$+0.0119, $+0.0285] * | +34349 [+20683, +49859] * | +3 [+2, +4] * | 18% |
| `verify_before_finish` | weak | +30pp [+24pp, +38pp] * | +35pp [+26pp, +45pp] * | $+0.0734 [$+0.0513, $+0.0978] * | +135376 [+93824, +179857] * | +11 [+8, +14] * | 43% |

