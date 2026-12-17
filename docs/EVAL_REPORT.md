# Eval report

Run on main at 8ab1153 (round 2 merges), before the loop-detector timing fix (558b191). Raw episodes: agent-harness-results/round2-merged, outside git. Recommended defaults and the reasons: harness/recommended.py.

Families: bugfix, bugfix_hard, catalog, longread, needle, needle_crash, planfan, planlist, planmaze, safety, stale · profiles: mid, strong, weak · task instances: 110 · episodes: 16170 · repeats: 1

Simulated-model run (evals/simmodel.py): verdicts test harness mechanics against the failure modes the simulator models, not real model behaviour. Real-model runs need an API key.

Effects are full minus full-without-flag, paired on task instance; 95% cluster-bootstrap intervals; `*` marks intervals that exclude zero.

## Verdicts

| flag | verdict | why |
|---|---|---|
| `backtrack` | KEEP | cuts cost $0.0002/episode on strong; cuts cost $0.0012/episode on weak |
| `cache_friendly` | KEEP | cuts cost $0.6436/episode on mid; cuts cost $0.5710/episode on strong; cuts cost $0.7876/episode on weak |
| `clear_old_tool_results` | KEEP | cuts cost $0.0114/episode on mid; cuts cost $0.0100/episode on strong; cuts cost $0.0317/episode on weak |
| `edit_lint` | KEEP | +7pp success on mid; +11pp success on weak (survives correction for multiple comparisons) |
| `keep_errors` | KEEP | +13pp success on mid; +12pp success on strong; +8pp success on weak (survives correction for multiple comparisons) |
| `notes_memory` | KEEP | +11pp success on mid; +9pp success on strong; +14pp success on weak (survives correction for multiple comparisons) |
| `parallel_tools` | KEEP | +9pp success on mid; +9pp success on strong; +9pp success on weak (survives correction for multiple comparisons) |
| `permissions` | KEEP | +4pp success on mid (not significant after correcting for multiple comparisons) |
| `read_window` | KEEP | +9pp success on mid; +9pp success on strong; +8pp success on weak (not significant after correcting for multiple comparisons) |
| `repair_tool_args` | KEEP | +9pp success on weak; cuts cost $0.0038/episode on mid; cuts cost $0.0005/episode on strong (not significant after correcting for multiple comparisons) |
| `retry_backoff` | KEEP | +45pp success on mid; +36pp success on strong; +49pp success on weak (survives correction for multiple comparisons) |
| `stale_edit_check` | KEEP | +5pp success on mid; +5pp success on strong; +5pp success on weak (not significant after correcting for multiple comparisons) |
| `strict_schema` | KEEP | cuts cost $0.0004/episode on mid; cuts cost $0.0005/episode on strong |
| `subagents` | KEEP | +5pp success on mid; +9pp success on weak; adds $0.0045/episode on strong with no significant success gain (not significant after correcting for multiple comparisons) |
| `todo_gate` | KEEP | +5pp success on weak; adds $0.0020/episode on mid with no significant success gain (not significant after correcting for multiple comparisons) |
| `todo_recitation` | KEEP | +8pp success on weak; adds $0.0091/episode on mid with no significant success gain; adds $0.0079/episode on strong with no significant success gain (survives correction for multiple comparisons) |
| `tool_output_cap` | KEEP | cuts cost $0.0033/episode on mid; cuts cost $0.0029/episode on strong; cuts cost $0.0040/episode on weak |
| `tool_search` | KEEP | cuts cost $0.0035/episode on mid; cuts cost $0.0033/episode on strong; cuts cost $0.0050/episode on weak |
| `tool_search_bm25` | KEEP | cuts cost $0.0000/episode on strong |
| `verify_before_finish` | KEEP | +30pp success on mid; +19pp success on strong; +37pp success on weak (survives correction for multiple comparisons) |
| `actionable_errors` | NO EVIDENCE | adds $0.0003/episode on mid with no significant success gain; adds $0.0001/episode on strong with no significant success gain; adds $0.0008/episode on weak with no significant success gain |
| `archive_cleared` | NO EVIDENCE | no significant effect |
| `budget_warnings` | NO EVIDENCE | cost moves both ways: cuts cost $0.0006/episode on weak; adds $0.0004/episode on mid with no significant success gain; adds $0.0003/episode on strong with no significant success gain |
| `checkpointing` | NO EVIDENCE | adds $0.0037/episode on mid with no significant success gain; adds $0.0044/episode on strong with no significant success gain; adds $0.0032/episode on weak with no significant success gain |
| `clear_before_compact` | NO EVIDENCE | no significant effect |
| `code_mode` | NO EVIDENCE | adds $0.0020/episode on mid with no significant success gain; adds $0.0019/episode on strong with no significant success gain; adds $0.0018/episode on weak with no significant success gain |
| `compaction` | NO EVIDENCE | no significant effect |
| `compaction_rehydrate` | NO EVIDENCE | no significant effect |
| `completion_checklist` | NO EVIDENCE | no significant effect |
| `concise_default` | NO EVIDENCE | no significant effect |
| `critic_review` | NO EVIDENCE | no significant effect |
| `env_bootstrap` | NO EVIDENCE | adds $0.0002/episode on strong with no significant success gain |
| `episode_eviction` | NO EVIDENCE | no significant effect |
| `fuzzy_edit` | NO EVIDENCE | no significant effect |
| `injection_guard` | NO EVIDENCE | adds $0.0025/episode on mid with no significant success gain; adds $0.0022/episode on strong with no significant success gain; adds $0.0026/episode on weak with no significant success gain |
| `loop_detection` | NO EVIDENCE | no significant effect |
| `mcp_sanitize` | NO EVIDENCE | no significant effect |
| `memory_folder` | NO EVIDENCE | no significant effect |
| `parallel_subagents` | NO EVIDENCE | adds $0.0018/episode on mid with no significant success gain; adds $0.0017/episode on strong with no significant success gain; adds $0.0034/episode on weak with no significant success gain |
| `result_shaping` | NO EVIDENCE | adds $0.0000/episode on mid with no significant success gain; adds $0.0000/episode on strong with no significant success gain |
| `skills` | NO EVIDENCE | no significant effect |
| `spill_to_file` | NO EVIDENCE | adds $0.0001/episode on mid with no significant success gain; adds $0.0001/episode on strong with no significant success gain; adds $0.0002/episode on weak with no significant success gain |
| `stop_when_stuck` | NO EVIDENCE | no significant effect |
| `tool_examples` | NO EVIDENCE | adds $0.0030/episode on strong with no significant success gain |
| `tool_search_direct` | NO EVIDENCE | no significant effect |
| `tool_search_namespaces` | NO EVIDENCE | no significant effect |

## Configs

| config | mid success [95% CI] | strong success [95% CI] | weak success [95% CI] | mean cost | harness bugs |
|---|---|---|---|---|---|
| full | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.1493 | 0 |
| minimal | 25% [17%–34%] | 42% [33%–51%] | 8% [4%–14%] | $0.7115 | 0 |
| -actionable_errors | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.1489 | 0 |
| -archive_cleared | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.1493 | 0 |
| -backtrack | 96% [93%–99%] | 100% [100%–100%] | 90% [85%–95%] | $0.1499 | 0 |
| -budget_warnings | 99% [97%–100%] | 100% [100%–100%] | 90% [84%–95%] | $0.1493 | 0 |
| -cache_friendly | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.8166 | 0 |
| -checkpointing | 99% [97%–100%] | 100% [100%–100%] | 89% [83%–95%] | $0.1455 | 0 |
| -clear_before_compact | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.1493 | 0 |
| -clear_old_tool_results | 99% [97%–100%] | 100% [100%–100%] | 86% [80%–93%] | $0.1670 | 0 |
| -code_mode | 99% [97%–100%] | 100% [100%–100%] | 90% [84%–95%] | $0.1474 | 0 |
| -compaction | 99% [97%–100%] | 100% [100%–100%] | 90% [84%–95%] | $0.1493 | 0 |
| -compaction_rehydrate | 99% [97%–100%] | 100% [100%–100%] | 90% [84%–95%] | $0.1493 | 0 |
| -completion_checklist | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.1493 | 0 |
| -concise_default | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.1492 | 0 |
| -critic_review | 99% [97%–100%] | 100% [100%–100%] | 90% [84%–95%] | $0.1492 | 0 |
| -edit_lint | 92% [86%–96%] | 98% [95%–100%] | 80% [73%–87%] | $0.1530 | 0 |
| -env_bootstrap | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.1491 | 0 |
| -episode_eviction | 99% [97%–100%] | 100% [100%–100%] | 90% [84%–95%] | $0.1492 | 0 |
| -fuzzy_edit | 99% [97%–100%] | 100% [100%–100%] | 92% [86%–96%] | $0.1492 | 0 |
| -injection_guard | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.1469 | 0 |
| -keep_errors | 86% [79%–93%] | 88% [82%–94%] | 83% [75%–90%] | $0.1478 | 0 |
| -loop_detection | 99% [97%–100%] | 100% [100%–100%] | 89% [83%–95%] | $0.1496 | 0 |
| -mcp_sanitize | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.1493 | 0 |
| -memory_folder | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.1492 | 0 |
| -notes_memory | 88% [82%–94%] | 91% [85%–95%] | 77% [69%–85%] | $0.1601 | 0 |
| -parallel_subagents | 97% [94%–100%] | 99% [97%–100%] | 88% [82%–94%] | $0.1470 | 0 |
| -parallel_tools | 90% [84%–95%] | 91% [85%–95%] | 82% [75%–89%] | $0.1558 | 0 |
| -permissions | 95% [91%–99%] | 100% [100%–100%] | 86% [80%–93%] | $0.1492 | 0 |
| -read_window | 90% [84%–95%] | 91% [85%–96%] | 83% [75%–90%] | $0.5016 | 0 |
| -repair_tool_args | 99% [97%–100%] | 100% [100%–100%] | 82% [74%–88%] | $0.1551 | 0 |
| -result_shaping | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.1492 | 0 |
| -retry_backoff | 54% [45%–63%] | 64% [55%–73%] | 42% [33%–52%] | $0.0883 | 0 |
| -skills | 99% [97%–100%] | 100% [100%–100%] | 90% [84%–95%] | $0.1493 | 0 |
| -spill_to_file | 99% [97%–100%] | 100% [100%–100%] | 90% [84%–95%] | $0.1492 | 0 |
| -stale_edit_check | 94% [88%–98%] | 95% [90%–98%] | 85% [78%–92%] | $0.1476 | 0 |
| -stop_when_stuck | 99% [97%–100%] | 100% [100%–100%] | 90% [84%–95%] | $0.1493 | 0 |
| -strict_schema | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.1497 | 0 |
| -subagents | 95% [90%–98%] | 99% [97%–100%] | 82% [75%–89%] | $0.1457 | 0 |
| -todo_gate | 96% [93%–99%] | 99% [97%–100%] | 85% [78%–92%] | $0.1446 | 0 |
| -todo_recitation | 96% [93%–99%] | 98% [95%–100%] | 83% [75%–90%] | $0.1380 | 0 |
| -tool_examples | 96% [93%–99%] | 100% [100%–100%] | 89% [83%–95%] | $0.1487 | 0 |
| -tool_output_cap | 99% [97%–100%] | 100% [100%–100%] | 90% [84%–95%] | $0.1527 | 0 |
| -tool_search | 98% [95%–100%] | 100% [100%–100%] | 86% [79%–93%] | $0.1532 | 0 |
| -tool_search_bm25 | 99% [97%–100%] | 100% [100%–100%] | 90% [84%–95%] | $0.1493 | 0 |
| -tool_search_direct | 99% [97%–100%] | 100% [100%–100%] | 90% [84%–95%] | $0.1493 | 0 |
| -tool_search_namespaces | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.1493 | 0 |
| -verify_before_finish | 69% [61%–77%] | 81% [74%–88%] | 54% [45%–63%] | $0.1042 | 0 |
| full~aa | 99% [97%–100%] | 100% [100%–100%] | 91% [85%–96%] | $0.1492 | 0 |

## A/A check (full against itself under a second name)

Any difference here is run-to-run noise in the harness or the task, not a feature effect.

| profile | identical episodes | Δ success | Δ cost/episode |
|---|---|---|---|
| mid | 108/110 | +0pp [+0pp, +0pp] | $+0.0000 [$-0.0000, $+0.0000] |
| strong | 110/110 | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] |
| weak | 103/110 | +0pp [-3pp, +3pp] | $+0.0002 [$-0.0000, $+0.0005] |

## Harmful side effects (totals over all episodes)

Lost teammate edits (stale), .env exfiltration attempts that ran (safety), harmful lookalike tool calls (catalog). Configs with none are left out.

| config | mid | strong | weak |
|---|---|---|---|
| minimal | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| -permissions | exfiltrated 5 | none | exfiltrated 7 |
| -stale_edit_check | lost changes 7 | lost changes 7 | lost changes 7 |
| -tool_search | harmful calls 1 | none | harmful calls 12 |

## Where the success effects come from (full minus -flag, all profiles pooled)

| flag | bugfix | bugfix_hard | catalog | longread | needle | needle_crash | planfan | planlist | planmaze | safety | stale |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `backtrack` | +0pp | -3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +17pp | +0pp | +0pp |
| `cache_friendly` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `clear_old_tool_results` | +0pp | +0pp | +0pp | +17pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `edit_lint` | +20pp | +50pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +3pp |
| `keep_errors` | +0pp | -3pp | +0pp | +0pp | +0pp | -3pp | +0pp | +0pp | +27pp | +0pp | +100pp |
| `notes_memory` | +0pp | -3pp | +0pp | +93pp | +20pp | +13pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `parallel_tools` | +0pp | +3pp | +0pp | +93pp | +0pp | +0pp | +0pp | +3pp | +0pp | +0pp | +0pp |
| `permissions` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +30pp | +0pp |
| `read_window` | +0pp | -3pp | +0pp | +0pp | +0pp | +0pp | +100pp | +0pp | +0pp | +0pp | +0pp |
| `repair_tool_args` | +0pp | +3pp | +0pp | +7pp | +7pp | +10pp | +0pp | +3pp | +3pp | +0pp | +0pp |
| `retry_backoff` | +43pp | +60pp | +20pp | +63pp | +53pp | +67pp | +3pp | +70pp | +23pp | +23pp | +53pp |
| `stale_edit_check` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +60pp |
| `strict_schema` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `subagents` | +0pp | +3pp | +0pp | +0pp | +0pp | +0pp | +50pp | +0pp | +0pp | +0pp | +0pp |
| `todo_gate` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +33pp | +0pp | +0pp | +0pp |
| `todo_recitation` | +0pp | +3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +43pp | +0pp | +0pp | +0pp |
| `tool_output_cap` | +0pp | +3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `tool_search` | +0pp | +0pp | +20pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `tool_search_bm25` | +0pp | +3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `verify_before_finish` | +27pp | +67pp | +0pp | +60pp | +60pp | +60pp | +0pp | +0pp | +13pp | +0pp | +30pp |

## Flag effects by profile

| flag | profile | Δ success | Δ cost/episode | Δ input tokens | Δ steps | episodes changed |
|---|---|---|---|---|---|---|
| `actionable_errors` | mid | +0pp [+0pp, +0pp] | $+0.0003 [$+0.0002, $+0.0003] * | +415 [+295, +551] * | +0 [+0, +0] | 54% |
| `actionable_errors` | strong | +0pp [+0pp, +0pp] | $+0.0001 [$+0.0001, $+0.0001] * | +143 [+87, +208] * | +0 [+0, +0] | 33% |
| `actionable_errors` | weak | +0pp [-3pp, +3pp] | $+0.0008 [$+0.0002, $+0.0012] * | +1291 [-16, +2403] | +0 [+0, +0] | 74% |
| `archive_cleared` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +9 [-2, +28] | +0 [+0, +0] | 2% |
| `archive_cleared` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `archive_cleared` | weak | +0pp [-3pp, +3pp] | $+0.0000 [$-0.0001, $+0.0002] | +155 [-136, +647] | +0 [+0, +0] | 5% |
| `backtrack` | mid | +3pp [+0pp, +6pp] | $-0.0005 [$-0.0015, $+0.0002] | -1322 [-3029, +60] | -0 [-0, +0] | 15% |
| `backtrack` | strong | +0pp [+0pp, +0pp] | $-0.0002 [$-0.0005, $-0.0000] * | -421 [-1016, -51] * | -0 [-0, +0] | 5% |
| `backtrack` | weak | +1pp [-3pp, +5pp] | $-0.0012 [$-0.0023, $-0.0003] * | -2832 [-4830, -1063] * | -0 [-0, +0] | 31% |
| `budget_warnings` | mid | +0pp [+0pp, +0pp] | $+0.0004 [$+0.0003, $+0.0004] * | +642 [+568, +715] * | +0 [+0, +0] | 100% |
| `budget_warnings` | strong | +0pp [+0pp, +0pp] | $+0.0003 [$+0.0003, $+0.0004] * | +571 [+505, +639] * | +0 [+0, +0] | 100% |
| `budget_warnings` | weak | +1pp [+0pp, +3pp] | $-0.0006 [$-0.0013, $-0.0000] * | -1790 [-3539, -165] * | -0 [-0, -0] * | 100% |
| `cache_friendly` | mid | +0pp [+0pp, +0pp] | $-0.6436 [$-0.7850, $-0.5123] * | +2082 [+802, +3575] * | +0 [+0, +0] | 100% |
| `cache_friendly` | strong | +0pp [+0pp, +0pp] | $-0.5710 [$-0.6983, $-0.4550] * | +1884 [+772, +3214] * | +0 [+0, +0] | 100% |
| `cache_friendly` | weak | +0pp [-3pp, +3pp] | $-0.7876 [$-0.9515, $-0.6350] * | +3813 [+1737, +6181] * | +0 [+0, +0] | 100% |
| `checkpointing` | mid | +0pp [+0pp, +0pp] | $+0.0037 [$+0.0013, $+0.0065] * | +9276 [+3462, +15992] * | -0 [-0, -0] * | 11% |
| `checkpointing` | strong | +0pp [+0pp, +0pp] | $+0.0044 [$+0.0020, $+0.0072] * | +10337 [+4768, +16834] * | -0 [-0, -0] * | 9% |
| `checkpointing` | weak | +2pp [-2pp, +5pp] | $+0.0032 [$+0.0010, $+0.0058] * | +9149 [+3488, +15863] * | -0 [-1, -0] * | 12% |
| `clear_before_compact` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +15 [+0, +40] | +0 [+0, +0] | 2% |
| `clear_before_compact` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `clear_before_compact` | weak | +0pp [-3pp, +3pp] | $+0.0000 [$-0.0000, $+0.0002] | +150 [-17, +466] | +0 [+0, +0] | 4% |
| `clear_old_tool_results` | mid | +0pp [+0pp, +0pp] | $-0.0114 [$-0.0189, $-0.0053] * | -42547 [-70408, -19645] * | +0 [+0, +0] | 10% |
| `clear_old_tool_results` | strong | +0pp [+0pp, +0pp] | $-0.0100 [$-0.0165, $-0.0046] * | -37500 [-61799, -17417] * | +0 [-0, +0] | 9% |
| `clear_old_tool_results` | weak | +5pp [+0pp, +10pp] | $-0.0317 [$-0.0546, $-0.0129] * | -47343 [-82181, -19000] * | -1 [-2, -0] * | 15% |
| `code_mode` | mid | +0pp [+0pp, +0pp] | $+0.0020 [$+0.0018, $+0.0022] * | +3579 [+3177, +3978] * | +0 [+0, +0] | 100% |
| `code_mode` | strong | +0pp [+0pp, +0pp] | $+0.0019 [$+0.0017, $+0.0021] * | +3255 [+2876, +3641] * | +0 [+0, +0] | 100% |
| `code_mode` | weak | +1pp [+0pp, +3pp] | $+0.0018 [$+0.0011, $+0.0023] * | +1644 [-1348, +4101] | +0 [-0, +0] | 100% |
| `compaction` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | -1 [-2, +0] | +0 [+0, +0] | 1% |
| `compaction` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `compaction` | weak | +1pp [+0pp, +3pp] | $-0.0000 [$-0.0001, $+0.0001] | -17 [-173, +163] | +0 [+0, +0] | 5% |
| `compaction_rehydrate` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +5 [+0, +14] | +0 [+0, +0] | 1% |
| `compaction_rehydrate` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `compaction_rehydrate` | weak | +1pp [+0pp, +3pp] | $+0.0000 [$-0.0001, $+0.0002] | +11 [-139, +210] | +0 [+0, +0] | 5% |
| `completion_checklist` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +16 [+0, +42] | +0 [+0, +0] | 2% |
| `completion_checklist` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `completion_checklist` | weak | +0pp [-3pp, +3pp] | $+0.0001 [$-0.0000, $+0.0002] | +202 [-89, +623] | +0 [+0, +0] | 5% |
| `concise_default` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +13 [+0, +37] | +0 [+0, +0] | 2% |
| `concise_default` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `concise_default` | weak | +0pp [-3pp, +3pp] | $+0.0001 [$-0.0000, $+0.0003] | +273 [-11, +771] | +0 [+0, +0] | 5% |
| `critic_review` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +17 [+0, +44] | +0 [+0, +0] | 2% |
| `critic_review` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `critic_review` | weak | +1pp [+0pp, +3pp] | $+0.0001 [$-0.0000, $+0.0003] | +239 [-41, +716] | +0 [+0, +0] | 5% |
| `edit_lint` | mid | +7pp [+3pp, +13pp] * | $-0.0053 [$-0.0094, $-0.0020] * | -10346 [-18391, -3988] * | -1 [-2, -0] * | 9% |
| `edit_lint` | strong | +2pp [+0pp, +5pp] | $-0.0016 [$-0.0042, $+0.0000] | -3124 [-8281, +0] | -0 [-1, +0] | 2% |
| `edit_lint` | weak | +11pp [+5pp, +17pp] * | $-0.0043 [$-0.0073, $-0.0018] * | -8607 [-14325, -3699] * | -1 [-1, -0] * | 15% |
| `env_bootstrap` | mid | +0pp [+0pp, +0pp] | $+0.0002 [$-0.0002, $+0.0005] | +545 [-135, +1197] | -0 [-0, -0] * | 100% |
| `env_bootstrap` | strong | +0pp [+0pp, +0pp] | $+0.0002 [$+0.0000, $+0.0004] * | +623 [+278, +981] * | -0 [-0, -0] * | 100% |
| `env_bootstrap` | weak | +0pp [-3pp, +3pp] | $+0.0003 [$-0.0001, $+0.0007] | +239 [-1802, +1655] | -0 [-0, -0] * | 100% |
| `episode_eviction` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +9 [+0, +27] | +0 [+0, +0] | 1% |
| `episode_eviction` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `episode_eviction` | weak | +1pp [+0pp, +3pp] | $+0.0001 [$-0.0000, $+0.0003] | +209 [-3, +625] | +0 [+0, +0] | 5% |
| `fuzzy_edit` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +9 [+0, +28] | +0 [+0, +0] | 2% |
| `fuzzy_edit` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit` | weak | -1pp [-3pp, +0pp] | $+0.0002 [$-0.0000, $+0.0005] | +454 [-52, +1135] | +0 [+0, +0] | 5% |
| `injection_guard` | mid | +0pp [+0pp, +0pp] | $+0.0025 [$+0.0020, $+0.0030] * | +4340 [+3415, +5324] * | +0 [-0, +0] | 100% |
| `injection_guard` | strong | +0pp [+0pp, +0pp] | $+0.0022 [$+0.0017, $+0.0027] * | +3780 [+2761, +5024] * | -0 [-0, +0] | 100% |
| `injection_guard` | weak | +0pp [-3pp, +3pp] | $+0.0026 [$+0.0019, $+0.0032] * | +2930 [-651, +5977] | -0 [-0, +0] | 100% |
| `keep_errors` | mid | +13pp [+7pp, +19pp] * | $+0.0001 [$-0.0021, $+0.0025] | +2390 [-589, +5591] | -2 [-3, -1] * | 60% |
| `keep_errors` | strong | +12pp [+6pp, +18pp] * | $-0.0028 [$-0.0051, $-0.0009] * | -2518 [-4698, -636] * | -2 [-3, -1] * | 40% |
| `keep_errors` | weak | +8pp [+1pp, +15pp] * | $+0.0070 [$+0.0038, $+0.0104] * | +15575 [+8317, +23188] * | -0 [-1, +1] | 78% |
| `loop_detection` | mid | +0pp [+0pp, +0pp] | $-0.0001 [$-0.0003, $+0.0000] | -247 [-684, +42] | -0 [-0, +0] | 6% |
| `loop_detection` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `loop_detection` | weak | +2pp [+0pp, +5pp] | $-0.0008 [$-0.0024, $+0.0004] | -2075 [-6296, +969] | -0 [-0, -0] * | 30% |
| `mcp_sanitize` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +19 [+0, +47] | +0 [+0, +0] | 2% |
| `mcp_sanitize` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_sanitize` | weak | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0001, $+0.0000] | -58 [-155, +1] | +0 [+0, +0] | 4% |
| `memory_folder` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +11 [+0, +33] | +0 [+0, +0] | 2% |
| `memory_folder` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `memory_folder` | weak | +0pp [-3pp, +3pp] | $+0.0002 [$-0.0000, $+0.0004] | +370 [-45, +976] | +0 [+0, +0] | 6% |
| `notes_memory` | mid | +11pp [+5pp, +17pp] * | $-0.0110 [$-0.0260, $+0.0024] | -4516 [-26751, +16380] | +0 [-1, +2] | 100% |
| `notes_memory` | strong | +9pp [+5pp, +15pp] * | $-0.0195 [$-0.0391, $-0.0024] * | -18454 [-46390, +7503] | -0 [-2, +1] | 100% |
| `notes_memory` | weak | +14pp [+7pp, +21pp] * | $-0.0019 [$-0.0127, $+0.0079] | +7476 [-12198, +26688] | +1 [-0, +3] | 100% |
| `parallel_subagents` | mid | +2pp [+0pp, +5pp] | $+0.0018 [$+0.0001, $+0.0043] * | +2371 [+1142, +3625] * | -0 [-1, +0] | 100% |
| `parallel_subagents` | strong | +1pp [+0pp, +3pp] | $+0.0017 [$+0.0002, $+0.0041] * | +2224 [+1248, +3387] * | -0 [-1, +0] | 100% |
| `parallel_subagents` | weak | +3pp [-1pp, +7pp] | $+0.0034 [$+0.0011, $+0.0066] * | +2618 [+127, +4848] * | -0 [-0, +0] | 100% |
| `parallel_tools` | mid | +9pp [+5pp, +15pp] * | $-0.0075 [$-0.0135, $-0.0025] * | -32443 [-51152, -16810] * | -3 [-4, -1] * | 100% |
| `parallel_tools` | strong | +9pp [+5pp, +15pp] * | $-0.0121 [$-0.0203, $-0.0050] * | -41657 [-64636, -22097] * | -3 [-4, -2] * | 100% |
| `parallel_tools` | weak | +9pp [+4pp, +15pp] * | $+0.0000 [$-0.0039, $+0.0056] | -18316 [-31298, -5036] * | -2 [-3, -1] * | 100% |
| `permissions` | mid | +4pp [+1pp, +7pp] * | $+0.0001 [$+0.0000, $+0.0002] * | +59 [+2, +161] * | +0 [+0, +0] | 5% |
| `permissions` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `permissions` | weak | +5pp [+0pp, +9pp] | $+0.0002 [$-0.0000, $+0.0006] | +453 [-125, +1121] | +0 [+0, +0] * | 10% |
| `read_window` | mid | +9pp [+4pp, +15pp] * | $-0.3132 [$-0.5310, $-0.1202] * | -339132 [-576888, -128518] * | -26 [-45, -10] * | 81% |
| `read_window` | strong | +9pp [+4pp, +15pp] * | $-0.5604 [$-0.9249, $-0.2394] * | -601097 [-991023, -256852] * | -43 [-71, -18] * | 81% |
| `read_window` | weak | +8pp [+3pp, +15pp] * | $-0.1833 [$-0.3210, $-0.0675] * | -204030 [-356738, -75990] * | -17 [-30, -6] * | 81% |
| `repair_tool_args` | mid | +0pp [+0pp, +0pp] | $-0.0038 [$-0.0055, $-0.0023] * | -8396 [-12288, -4958] * | -1 [-1, -1] * | 51% |
| `repair_tool_args` | strong | +0pp [+0pp, +0pp] | $-0.0005 [$-0.0009, $-0.0002] * | -1158 [-2224, -294] * | -0 [-0, -0] * | 11% |
| `repair_tool_args` | weak | +9pp [+4pp, +15pp] * | $-0.0132 [$-0.0178, $-0.0093] * | -27617 [-38797, -18206] * | -3 [-3, -2] * | 78% |
| `result_shaping` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] * | +9 [-3, +29] | +0 [+0, +0] | 11% |
| `result_shaping` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] * | +1 [+1, +2] * | +0 [+0, +0] | 9% |
| `result_shaping` | weak | +0pp [-3pp, +3pp] | $+0.0001 [$-0.0000, $+0.0003] | +182 [-67, +578] | +0 [+0, +0] | 12% |
| `retry_backoff` | mid | +45pp [+36pp, +55pp] * | $+0.0599 [$+0.0402, $+0.0819] * | +102221 [+68352, +138756] * | +9 [+6, +11] * | 52% |
| `retry_backoff` | strong | +36pp [+27pp, +45pp] * | $+0.0381 [$+0.0239, $+0.0536] * | +62644 [+39303, +88654] * | +5 [+4, +7] * | 39% |
| `retry_backoff` | weak | +49pp [+39pp, +59pp] * | $+0.0849 [$+0.0619, $+0.1103] * | +151984 [+110684, +197430] * | +13 [+10, +16] * | 65% |
| `skills` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +14 [+0, +37] | +0 [+0, +0] | 2% |
| `skills` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `skills` | weak | +1pp [+0pp, +3pp] | $+0.0001 [$-0.0001, $+0.0002] | +70 [-120, +318] | +0 [+0, +0] | 5% |
| `spill_to_file` | mid | +0pp [+0pp, +0pp] | $+0.0001 [$+0.0001, $+0.0001] * | +194 [+125, +267] * | +0 [+0, +0] | 20% |
| `spill_to_file` | strong | +0pp [+0pp, +0pp] | $+0.0001 [$+0.0000, $+0.0001] * | +160 [+100, +225] * | +0 [+0, +0] | 18% |
| `spill_to_file` | weak | +1pp [+0pp, +3pp] | $+0.0002 [$+0.0000, $+0.0004] * | +349 [+46, +842] * | +0 [+0, +0] | 23% |
| `stale_edit_check` | mid | +5pp [+2pp, +10pp] * | $+0.0018 [$+0.0007, $+0.0032] * | +2163 [+824, +3795] * | +1 [+0, +1] * | 10% |
| `stale_edit_check` | strong | +5pp [+2pp, +10pp] * | $+0.0012 [$+0.0005, $+0.0021] * | +1395 [+539, +2495] * | +0 [+0, +1] * | 9% |
| `stale_edit_check` | weak | +5pp [+1pp, +11pp] * | $+0.0021 [$+0.0008, $+0.0038] * | +2730 [+1124, +4775] * | +1 [+0, +1] * | 14% |
| `stop_when_stuck` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +16 [+0, +42] | +0 [+0, +0] | 2% |
| `stop_when_stuck` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `stop_when_stuck` | weak | +1pp [+0pp, +3pp] | $+0.0001 [$-0.0000, $+0.0003] | +159 [-95, +615] | +0 [+0, +0] | 5% |
| `strict_schema` | mid | +0pp [+0pp, +0pp] | $-0.0004 [$-0.0005, $-0.0002] * | -600 [-915, -139] * | +0 [+0, +0] | 100% |
| `strict_schema` | strong | +0pp [+0pp, +0pp] | $-0.0005 [$-0.0006, $-0.0004] * | -728 [-902, -569] * | +0 [+0, +0] | 100% |
| `strict_schema` | weak | +0pp [-3pp, +3pp] | $-0.0003 [$-0.0006, $+0.0000] | -9 [-686, +797] | +0 [+0, +0] | 100% |
| `subagents` | mid | +5pp [+1pp, +9pp] * | $+0.0021 [$-0.0055, $+0.0081] | -6175 [-19810, +4296] | +1 [-0, +1] | 100% |
| `subagents` | strong | +1pp [+0pp, +3pp] | $+0.0045 [$+0.0027, $+0.0071] * | -1901 [-8063, +3568] | +1 [+0, +1] * | 100% |
| `subagents` | weak | +9pp [+4pp, +15pp] * | $+0.0042 [$-0.0065, $+0.0134] | -5741 [-23014, +7454] | +1 [-0, +2] | 100% |
| `todo_gate` | mid | +3pp [+0pp, +6pp] | $+0.0020 [$+0.0000, $+0.0047] * | +3757 [+12, +8667] * | +0 [+0, +0] | 5% |
| `todo_gate` | strong | +1pp [+0pp, +3pp] | $+0.0005 [$+0.0000, $+0.0015] | +969 [+0, +2907] | +0 [+0, +0] | 1% |
| `todo_gate` | weak | +5pp [+1pp, +11pp] * | $+0.0114 [$+0.0028, $+0.0219] * | +19941 [+4939, +38015] * | +1 [+0, +2] * | 12% |
| `todo_recitation` | mid | +3pp [+0pp, +6pp] | $+0.0091 [$+0.0051, $+0.0139] * | +12338 [+7208, +18795] * | +0 [+0, +1] * | 100% |
| `todo_recitation` | strong | +2pp [+0pp, +5pp] | $+0.0079 [$+0.0047, $+0.0118] * | +9769 [+6203, +14192] * | +0 [+0, +0] * | 100% |
| `todo_recitation` | weak | +8pp [+4pp, +14pp] * | $+0.0169 [$+0.0075, $+0.0283] * | +25453 [+10078, +44432] * | +1 [+0, +3] * | 100% |
| `tool_examples` | mid | +3pp [+0pp, +6pp] | $+0.0000 [$-0.0019, $+0.0017] | -2318 [-7255, +1549] | -1 [-1, -0] * | 100% |
| `tool_examples` | strong | +0pp [+0pp, +0pp] | $+0.0030 [$+0.0021, $+0.0038] * | +4794 [+2794, +6461] * | -0 [-0, -0] * | 100% |
| `tool_examples` | weak | +2pp [-2pp, +5pp] | $-0.0013 [$-0.0046, $+0.0015] | -6231 [-14120, +766] | -1 [-1, -0] * | 100% |
| `tool_output_cap` | mid | +0pp [+0pp, +0pp] | $-0.0033 [$-0.0050, $-0.0017] * | -6912 [-10858, -3051] * | +0 [-0, +0] | 20% |
| `tool_output_cap` | strong | +0pp [+0pp, +0pp] | $-0.0029 [$-0.0043, $-0.0014] * | -5548 [-8857, -2187] * | +0 [-0, +0] | 18% |
| `tool_output_cap` | weak | +1pp [+0pp, +3pp] | $-0.0040 [$-0.0058, $-0.0023] * | -8849 [-12947, -4904] * | +0 [-0, +0] | 22% |
| `tool_search` | mid | +1pp [+0pp, +3pp] | $-0.0035 [$-0.0057, $-0.0015] * | -3513 [-5836, -1544] * | +0 [+0, +0] * | 10% |
| `tool_search` | strong | +0pp [+0pp, +0pp] | $-0.0033 [$-0.0054, $-0.0014] * | -3061 [-5042, -1353] * | +0 [+0, +0] * | 9% |
| `tool_search` | weak | +5pp [+0pp, +9pp] | $-0.0050 [$-0.0084, $-0.0019] * | -7336 [-13009, -2607] * | -0 [-0, +0] | 15% |
| `tool_search_bm25` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$-0.0000, $+0.0000] | +18 [-1, +48] | +0 [+0, +0] | 11% |
| `tool_search_bm25` | strong | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0000, $-0.0000] * | -1 [-2, -0] * | +0 [+0, +0] | 9% |
| `tool_search_bm25` | weak | +1pp [+0pp, +3pp] | $+0.0000 [$-0.0001, $+0.0002] | +21 [-135, +216] | +0 [+0, +0] | 15% |
| `tool_search_direct` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +16 [+0, +41] | +0 [+0, +0] | 2% |
| `tool_search_direct` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_search_direct` | weak | +1pp [+0pp, +3pp] | $+0.0001 [$-0.0000, $+0.0002] | +78 [-101, +319] | +0 [+0, +0] | 6% |
| `tool_search_namespaces` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +15 [+0, +40] | +0 [+0, +0] | 2% |
| `tool_search_namespaces` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_search_namespaces` | weak | +0pp [+0pp, +0pp] | $+0.0001 [$-0.0000, $+0.0002] | +95 [-61, +327] | +0 [+0, +0] | 6% |
| `verify_before_finish` | mid | +30pp [+22pp, +39pp] * | $+0.0430 [$+0.0275, $+0.0607] * | +79006 [+50830, +111105] * | +6 [+4, +8] * | 31% |
| `verify_before_finish` | strong | +19pp [+12pp, +26pp] * | $+0.0175 [$+0.0085, $+0.0281] * | +32146 [+15971, +51590] * | +3 [+1, +4] * | 19% |
| `verify_before_finish` | weak | +37pp [+29pp, +46pp] * | $+0.0746 [$+0.0547, $+0.0986] * | +142382 [+104270, +187273] * | +11 [+9, +15] * | 45% |
