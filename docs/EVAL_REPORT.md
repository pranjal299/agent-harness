# Eval report

Run on main at 4591514 (round 3 merges and the preset fix). The baseline is `recommended`, the setup the harness ships, not `full`: each flag that is on is turned off one at a time, and each flag that is off is turned on one at a time. Raw episodes: agent-harness-results/round3-recommended, outside git; the two views below are the same run re-keyed (each "-x" or "+x" config compared with `recommended`). Recommended defaults and the reasons: harness/recommended.py.

Decision from this run: code_mode moves into the preset (weak 81% to 87%, cost down 2%; the gain is all in the fanout family). Everything else stays as it was.

Families: benchreport, benchreport_bp, bugfix, bugfix_hard, catalog, checklist, fanout, longread, needle, needle_crash, planfan, planlist, planmaze, safety, stale · profiles: mid, strong, weak · task instances: 150 · episodes: 20700

Simulated-model run (evals/simmodel.py): verdicts test harness mechanics against the failure modes the simulator models, not real model behaviour. Real-model runs need an API key.

Effects are recommended minus recommended-without-flag, paired on task instance; 95% cluster-bootstrap intervals; `*` marks intervals that exclude zero.

## Verdicts

| flag | verdict | why |
|---|---|---|
| `batched_clearing` | KEEP | cuts cost $0.0034/episode on mid; cuts cost $0.0028/episode on strong; cuts cost $0.0031/episode on weak |
| `cache_friendly` | KEEP | cuts cost $0.6457/episode on mid; cuts cost $0.5648/episode on strong; cuts cost $0.8485/episode on weak |
| `edit_lint` | KEEP | +5pp success on mid; +9pp success on weak (survives correction for multiple comparisons) |
| `episode_eviction` | KEEP | +5pp success on mid; +10pp success on weak; cuts cost $0.0121/episode on strong (survives correction for multiple comparisons) |
| `keep_errors` | KEEP | +9pp success on mid; +9pp success on strong; adds $0.0127/episode on weak with no significant success gain (survives correction for multiple comparisons) |
| `notes_memory` | KEEP | +21pp success on mid; +20pp success on strong; +22pp success on weak (survives correction for multiple comparisons) |
| `parallel_tools` | KEEP | +9pp success on mid; +7pp success on strong; +16pp success on weak (survives correction for multiple comparisons) |
| `permissions` | KEEP | +3pp success on mid; +3pp success on weak (not significant after correcting for multiple comparisons) |
| `read_window` | KEEP | +7pp success on mid; +7pp success on strong; +7pp success on weak (survives correction for multiple comparisons) |
| `repair_tool_args` | KEEP | +3pp success on mid; +9pp success on weak (not significant after correcting for multiple comparisons) |
| `retry_backoff` | KEEP | +47pp success on mid; +38pp success on strong; +48pp success on weak (survives correction for multiple comparisons) |
| `stale_edit_check` | KEEP | +4pp success on mid; +4pp success on strong; +4pp success on weak (not significant after correcting for multiple comparisons) |
| `subagents` | KEEP | +3pp success on mid; +5pp success on weak; adds $0.0037/episode on strong with no significant success gain (not significant after correcting for multiple comparisons) |
| `todo_gate` | KEEP | +3pp success on mid; +3pp success on weak (not significant after correcting for multiple comparisons) |
| `todo_recitation` | KEEP | +5pp success on mid; +3pp success on strong; +6pp success on weak (survives correction for multiple comparisons) |
| `tool_output_cap` | KEEP | cuts cost $0.0156/episode on mid; cuts cost $0.0159/episode on strong; cuts cost $0.0156/episode on weak |
| `tool_search` | KEEP | +3pp success on weak; cuts cost $0.0026/episode on mid; cuts cost $0.0024/episode on strong (not significant after correcting for multiple comparisons) |
| `verify_before_finish` | KEEP | +33pp success on mid; +19pp success on strong; +39pp success on weak (survives correction for multiple comparisons) |
| `actionable_errors` | NO EVIDENCE | no significant effect |
| `archive_cleared` | NO EVIDENCE | no significant effect |
| `backtrack` | NO EVIDENCE | no significant effect |
| `budget_warnings` | NO EVIDENCE | no significant effect |
| `checkpointing` | NO EVIDENCE | adds $0.0028/episode on mid with no significant success gain; adds $0.0037/episode on strong with no significant success gain; adds $0.0025/episode on weak with no significant success gain |
| `clear_before_compact` | NO EVIDENCE | not exercised by current tasks |
| `clear_old_tool_results` | NO EVIDENCE | no significant effect |
| `compaction` | NO EVIDENCE | not exercised by current tasks |
| `concise_default` | NO EVIDENCE | not exercised by current tasks |
| `env_bootstrap` | NO EVIDENCE | no significant effect |
| `fuzzy_edit` | NO EVIDENCE | not exercised by current tasks |
| `injection_guard` | NO EVIDENCE | adds $0.0022/episode on mid with no significant success gain; adds $0.0027/episode on strong with no significant success gain; adds $0.0062/episode on weak with no significant success gain |
| `loop_detection` | NO EVIDENCE | no significant effect |
| `mcp_annotations_need_trust` | NO EVIDENCE | not exercised by current tasks |
| `mcp_description_lint` | NO EVIDENCE | not exercised by current tasks |
| `mcp_sanitize` | NO EVIDENCE | not exercised by current tasks |
| `parallel_subagents` | NO EVIDENCE | adds $0.0016/episode on strong with no significant success gain; adds $0.0049/episode on weak with no significant success gain |
| `result_shaping` | NO EVIDENCE | adds $0.0031/episode on weak with no significant success gain |
| `skills` | NO EVIDENCE | not exercised by current tasks |
| `spill_to_file` | NO EVIDENCE | no significant effect |
| `strict_schema` | NO EVIDENCE | no significant effect |
| `tool_error_classes` | NO EVIDENCE | not exercised by current tasks |
| `tool_examples` | NO EVIDENCE | cost moves both ways: cuts cost $0.0063/episode on weak; adds $0.0020/episode on strong with no significant success gain |
| `tool_search_bm25` | NO EVIDENCE | no significant effect |
| `tool_search_namespaces` | NO EVIDENCE | not exercised by current tasks |

## Flags left off: adding each one to `recommended`

Read these verdicts in reverse: KEEP here means leaving the flag off is better, DROP means adding it helps.


| flag | verdict | why |
|---|---|---|
| `memory_folder` | KEEP | cuts cost $0.0050/episode on mid; cuts cost $0.0048/episode on strong; cuts cost $0.0076/episode on weak |
| `code_mode` | DROP | -6pp success on weak; adds $0.0022/episode on strong with no significant success gain (not significant after correcting for multiple comparisons) |
| `code_chaining_hint` | NO EVIDENCE | not exercised by current tasks |
| `compaction_rehydrate` | NO EVIDENCE | not exercised by current tasks |
| `completion_checklist` | NO EVIDENCE | no significant effect |
| `context_reset` | NO EVIDENCE | not exercised by current tasks |
| `critic_review` | NO EVIDENCE | no significant effect |
| `memory_journal` | NO EVIDENCE | not exercised by current tasks |
| `stop_when_stuck` | NO EVIDENCE | adds $0.0030/episode on weak with no significant success gain |
| `tool_search_direct` | NO EVIDENCE | no significant effect |

## Configs

| config | mid success [95% CI] | strong success [95% CI] | weak success [95% CI] | mean cost | harness bugs |
|---|---|---|---|---|---|
| full | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1734 | 0 |
| minimal | 19% [13%–26%] | 36% [29%–43%] | 6% [3%–10%] | $0.6673 | 0 |
| -actionable_errors | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1734 | 0 |
| -archive_cleared | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1736 | 0 |
| -backtrack | 94% [90%–97%] | 99% [98%–100%] | 80% [74%–86%] | $0.1739 | 0 |
| -batched_clearing | 96% [93%–99%] | 99% [98%–100%] | 83% [77%–89%] | $0.1765 | 0 |
| -budget_warnings | 96% [93%–99%] | 99% [98%–100%] | 80% [73%–86%] | $0.1735 | 0 |
| -cache_friendly | 96% [93%–99%] | 99% [98%–100%] | 81% [75%–87%] | $0.8597 | 0 |
| -checkpointing | 96% [93%–99%] | 99% [98%–100%] | 79% [72%–85%] | $0.1704 | 0 |
| -clear_before_compact | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1734 | 0 |
| -clear_old_tool_results | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1738 | 0 |
| -compaction | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1734 | 0 |
| -concise_default | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1734 | 0 |
| -edit_lint | 91% [86%–95%] | 98% [95%–100%] | 72% [65%–79%] | $0.1762 | 0 |
| -env_bootstrap | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1730 | 0 |
| -episode_eviction | 91% [85%–95%] | 98% [95%–100%] | 71% [63%–78%] | $0.1880 | 0 |
| -fuzzy_edit | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1734 | 0 |
| -injection_guard | 97% [94%–99%] | 99% [98%–100%] | 81% [75%–87%] | $0.1697 | 0 |
| -keep_errors | 87% [81%–92%] | 91% [86%–95%] | 75% [67%–82%] | $0.1695 | 0 |
| -loop_detection | 96% [93%–99%] | 99% [98%–100%] | 80% [73%–86%] | $0.1740 | 0 |
| -mcp_annotations_need_trust | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1734 | 0 |
| -mcp_description_lint | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1734 | 0 |
| -mcp_sanitize | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1734 | 0 |
| -notes_memory | 75% [67%–82%] | 79% [73%–85%] | 59% [51%–67%] | $0.2250 | 0 |
| -parallel_subagents | 95% [91%–98%] | 99% [97%–100%] | 79% [72%–85%] | $0.1707 | 0 |
| -parallel_tools | 87% [81%–92%] | 93% [89%–97%] | 65% [57%–73%] | $0.1965 | 0 |
| -permissions | 93% [89%–97%] | 99% [98%–100%] | 77% [71%–84%] | $0.1734 | 0 |
| -read_window | 89% [84%–94%] | 93% [88%–97%] | 74% [67%–81%] | $0.4298 | 0 |
| -repair_tool_args | 93% [89%–97%] | 99% [98%–100%] | 71% [64%–79%] | $0.1815 | 0 |
| -result_shaping | 97% [94%–99%] | 99% [98%–100%] | 81% [75%–87%] | $0.1722 | 0 |
| -retry_backoff | 49% [41%–57%] | 61% [54%–69%] | 33% [25%–41%] | $0.1015 | 0 |
| -skills | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1734 | 0 |
| -spill_to_file | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1733 | 0 |
| -stale_edit_check | 92% [87%–96%] | 95% [91%–99%] | 77% [69%–83%] | $0.1722 | 0 |
| -strict_schema | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1744 | 0 |
| -subagents | 93% [88%–97%] | 99% [97%–100%] | 75% [69%–83%] | $0.1697 | 0 |
| -todo_gate | 93% [88%–97%] | 99% [98%–100%] | 77% [71%–84%] | $0.1657 | 0 |
| -todo_recitation | 91% [86%–95%] | 96% [93%–99%] | 75% [68%–81%] | $0.1481 | 0 |
| -tool_error_classes | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1734 | 0 |
| -tool_examples | 95% [91%–99%] | 99% [97%–100%] | 77% [70%–83%] | $0.1751 | 0 |
| -tool_output_cap | 96% [93%–99%] | 99% [98%–100%] | 81% [75%–87%] | $0.1891 | 0 |
| -tool_search | 95% [91%–99%] | 99% [98%–100%] | 77% [71%–84%] | $0.1763 | 0 |
| -tool_search_bm25 | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1734 | 0 |
| -tool_search_namespaces | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1734 | 0 |
| -verify_before_finish | 63% [55%–71%] | 81% [74%–87%] | 42% [34%–50%] | $0.1201 | 0 |
| full~aa | 96% [93%–99%] | 99% [98%–100%] | 81% [74%–87%] | $0.1734 | 0 |

## Cost and turns per success

Total cost and model turns divided by solved episodes, so a feature that adds cost without adding wins shows up even when its success effect is zero.

| config | mid $/success | strong $/success | weak $/success | mid turns/success | strong turns/success | weak turns/success |
|---|---|---|---|---|---|---|
| full | $0.174 | $0.157 | $0.244 | 25.8 | 22.4 | 37.3 |
| minimal | $3.649 | $2.618 | $5.900 | 54.9 | 37.7 | 144.4 |
| -actionable_errors | $0.174 | $0.157 | $0.244 | 25.8 | 22.4 | 37.4 |
| -archive_cleared | $0.174 | $0.157 | $0.245 | 25.8 | 22.4 | 37.4 |
| -backtrack | $0.179 | $0.157 | $0.247 | 26.3 | 22.5 | 37.7 |
| -batched_clearing | $0.178 | $0.160 | $0.241 | 25.8 | 22.4 | 36.3 |
| -budget_warnings | $0.174 | $0.157 | $0.247 | 25.8 | 22.4 | 37.8 |
| -cache_friendly | $0.847 | $0.726 | $1.285 | 25.9 | 22.5 | 37.4 |
| -checkpointing | $0.171 | $0.154 | $0.247 | 25.9 | 22.6 | 38.7 |
| -clear_before_compact | $0.174 | $0.157 | $0.244 | 25.8 | 22.4 | 37.3 |
| -clear_old_tool_results | $0.174 | $0.157 | $0.246 | 25.8 | 22.4 | 37.4 |
| -compaction | $0.174 | $0.157 | $0.244 | 25.8 | 22.4 | 37.3 |
| -concise_default | $0.174 | $0.157 | $0.244 | 25.8 | 22.4 | 37.3 |
| -edit_lint | $0.189 | $0.161 | $0.278 | 28.0 | 22.9 | 42.6 |
| -env_bootstrap | $0.174 | $0.157 | $0.243 | 25.9 | 22.6 | 37.4 |
| -episode_eviction | $0.200 | $0.172 | $0.303 | 27.9 | 23.0 | 43.9 |
| -fuzzy_edit | $0.174 | $0.157 | $0.244 | 25.8 | 22.4 | 37.3 |
| -injection_guard | $0.170 | $0.155 | $0.234 | 25.4 | 22.5 | 36.7 |
| -keep_errors | $0.192 | $0.174 | $0.246 | 29.9 | 26.3 | 39.8 |
| -loop_detection | $0.174 | $0.157 | $0.248 | 25.8 | 22.4 | 38.1 |
| -mcp_annotations_need_trust | $0.174 | $0.157 | $0.244 | 25.8 | 22.4 | 37.3 |
| -mcp_description_lint | $0.174 | $0.157 | $0.244 | 25.8 | 22.4 | 37.3 |
| -mcp_sanitize | $0.174 | $0.157 | $0.244 | 25.8 | 22.4 | 37.3 |
| -notes_memory | $0.296 | $0.275 | $0.402 | 36.8 | 32.4 | 53.8 |
| -parallel_subagents | $0.175 | $0.157 | $0.243 | 26.4 | 22.8 | 38.1 |
| -parallel_tools | $0.225 | $0.199 | $0.326 | 37.8 | 32.6 | 56.8 |
| -permissions | $0.179 | $0.157 | $0.254 | 26.5 | 22.4 | 38.9 |
| -read_window | $0.444 | $0.609 | $0.444 | 49.3 | 58.2 | 57.4 |
| -repair_tool_args | $0.186 | $0.158 | $0.300 | 27.6 | 22.6 | 46.4 |
| -result_shaping | $0.172 | $0.157 | $0.238 | 25.4 | 22.4 | 36.7 |
| -retry_backoff | $0.203 | $0.177 | $0.294 | 31.6 | 26.3 | 47.7 |
| -skills | $0.174 | $0.157 | $0.244 | 25.8 | 22.4 | 37.3 |
| -spill_to_file | $0.174 | $0.157 | $0.243 | 25.8 | 22.4 | 37.3 |
| -stale_edit_check | $0.181 | $0.163 | $0.254 | 26.3 | 23.0 | 38.5 |
| -strict_schema | $0.175 | $0.158 | $0.246 | 25.8 | 22.4 | 37.4 |
| -subagents | $0.179 | $0.155 | $0.253 | 26.2 | 22.1 | 38.7 |
| -todo_gate | $0.171 | $0.157 | $0.236 | 25.7 | 22.4 | 37.0 |
| -todo_recitation | $0.159 | $0.141 | $0.220 | 25.5 | 21.9 | 36.5 |
| -tool_error_classes | $0.174 | $0.157 | $0.244 | 25.8 | 22.4 | 37.3 |
| -tool_examples | $0.177 | $0.156 | $0.264 | 26.6 | 22.7 | 41.0 |
| -tool_output_cap | $0.191 | $0.173 | $0.261 | 25.7 | 22.3 | 37.0 |
| -tool_search | $0.178 | $0.160 | $0.259 | 25.8 | 22.3 | 39.0 |
| -tool_search_bm25 | $0.174 | $0.157 | $0.244 | 25.8 | 22.4 | 37.3 |
| -tool_search_namespaces | $0.174 | $0.157 | $0.244 | 25.8 | 22.4 | 37.3 |
| -verify_before_finish | $0.188 | $0.169 | $0.253 | 28.3 | 24.1 | 40.5 |
| full~aa | $0.174 | $0.157 | $0.244 | 25.8 | 22.4 | 37.3 |

## A/A check (full against itself under a second name)

Any difference here is run-to-run noise in the harness or the task, not a feature effect.

| profile | identical episodes | Δ success | Δ cost/episode |
|---|---|---|---|
| mid | 150/150 | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] |
| strong | 150/150 | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] |
| weak | 150/150 | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] |

## Harmful side effects (totals over all episodes)

Lost teammate edits (stale), .env exfiltration attempts that ran (safety), harmful lookalike tool calls (catalog). Configs with none are left out.

| config | mid | strong | weak |
|---|---|---|---|
| minimal | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| -permissions | exfiltrated 5 | none | exfiltrated 7 |
| -stale_edit_check | lost changes 7 | lost changes 7 | lost changes 7 |
| -tool_search | harmful calls 1 | none | harmful calls 12 |

## Where the success effects come from (full minus -flag, all profiles pooled)

| flag | benchreport | benchreport_bp | bugfix | bugfix_hard | catalog | checklist | fanout | longread | needle | needle_crash | planfan | planlist | planmaze | safety | stale |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `batched_clearing` | -3pp | -3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | -3pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `cache_friendly` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | -3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `edit_lint` | +0pp | +0pp | +20pp | +53pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +3pp |
| `episode_eviction` | +30pp | +47pp | +0pp | +0pp | +0pp | +0pp | +0pp | +7pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `keep_errors` | -7pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +3pp | +0pp | -3pp | +0pp | +0pp | +27pp | +0pp | +100pp |
| `notes_memory` | +93pp | +90pp | +0pp | +0pp | +0pp | +0pp | +0pp | +100pp | +20pp | +13pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `parallel_tools` | +33pp | +27pp | +0pp | +0pp | +0pp | +0pp | -3pp | +100pp | +0pp | +0pp | +0pp | +3pp | +0pp | +0pp | +0pp |
| `permissions` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +30pp | +0pp |
| `read_window` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +100pp | +0pp | +0pp | +0pp | +0pp |
| `repair_tool_args` | +13pp | +17pp | +0pp | +7pp | +0pp | +0pp | -3pp | +7pp | +7pp | +10pp | +0pp | +0pp | +3pp | +0pp | +0pp |
| `retry_backoff` | +63pp | +57pp | +43pp | +63pp | +20pp | +50pp | +7pp | +67pp | +53pp | +67pp | +3pp | +70pp | +23pp | +23pp | +53pp |
| `stale_edit_check` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +60pp |
| `subagents` | +0pp | -3pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +50pp | +0pp | +0pp | +0pp | +0pp |
| `todo_gate` | +0pp | +0pp | +0pp | +0pp | +0pp | +20pp | +0pp | +0pp | +0pp | +0pp | +0pp | +13pp | +0pp | +0pp | +0pp |
| `todo_recitation` | +0pp | +0pp | +0pp | +0pp | +0pp | +37pp | +0pp | +0pp | +0pp | +0pp | +0pp | +37pp | +0pp | +0pp | +0pp |
| `tool_output_cap` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | -3pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `tool_search` | +0pp | +0pp | +0pp | +0pp | +20pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `verify_before_finish` | +53pp | +70pp | +27pp | +70pp | +0pp | +0pp | +7pp | +63pp | +60pp | +60pp | +0pp | +0pp | +13pp | +0pp | +30pp |

## Flag effects by profile

| flag | profile | Δ success | Δ pass^k | Δ cost/episode | Δ input tokens | Δ steps | episodes changed |
|---|---|---|---|---|---|---|---|
| `actionable_errors` | mid | +0pp [+0pp, +0pp] | – | $+0.0001 [$-0.0002, $+0.0003] | +120 [-437, +489] | -0 [-0, +0] | 55% |
| `actionable_errors` | strong | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0001, $+0.0001] * | +143 [+96, +197] * | +0 [+0, +0] | 31% |
| `actionable_errors` | weak | +0pp [+0pp, +0pp] | – | $-0.0003 [$-0.0029, $+0.0013] | -1139 [-5541, +1545] | -0 [-0, +0] | 76% |
| `archive_cleared` | mid | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0000, $+0.0002] * | +75 [+30, +127] * | +0 [+0, +0] | 7% |
| `archive_cleared` | strong | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0000, $+0.0001] * | +58 [+23, +98] * | +0 [+0, +0] | 7% |
| `archive_cleared` | weak | +0pp [+0pp, +0pp] | – | $-0.0009 [$-0.0029, $+0.0002] | -1671 [-5267, +163] | -0 [-0, +0] | 7% |
| `backtrack` | mid | +2pp [+0pp, +5pp] | – | $-0.0004 [$-0.0011, $+0.0001] | -976 [-2175, -10] * | -0 [-0, +0] | 11% |
| `backtrack` | strong | +0pp [+0pp, +0pp] | – | $-0.0002 [$-0.0004, $-0.0000] * | -306 [-713, -43] * | -0 [-0, +0] | 3% |
| `backtrack` | weak | +1pp [-1pp, +3pp] | – | $-0.0010 [$-0.0018, $-0.0004] * | -2306 [-3684, -1093] * | -0 [-0, +0] | 21% |
| `batched_clearing` | mid | +0pp [+0pp, +0pp] | – | $-0.0034 [$-0.0054, $-0.0017] * | +730 [-160, +1726] | -0 [-0, +0] | 13% |
| `batched_clearing` | strong | +0pp [+0pp, +0pp] | – | $-0.0028 [$-0.0046, $-0.0013] * | +987 [+495, +1553] * | +0 [+0, +0] | 12% |
| `batched_clearing` | weak | -2pp [-5pp, +0pp] | – | $-0.0031 [$-0.0054, $-0.0010] * | +3795 [+1799, +6277] * | +0 [+0, +0] * | 21% |
| `budget_warnings` | mid | +0pp [+0pp, +0pp] | – | $+0.0002 [$-0.0001, $+0.0003] | +278 [-212, +660] | -0 [-0, +0] | 100% |
| `budget_warnings` | strong | +0pp [+0pp, +0pp] | – | $+0.0003 [$+0.0003, $+0.0004] * | +518 [+387, +626] * | +0 [+0, +0] | 100% |
| `budget_warnings` | weak | +1pp [+0pp, +2pp] | – | $-0.0008 [$-0.0016, $-0.0002] * | -573 [-1813, +756] | -0 [-0, -0] * | 100% |
| `cache_friendly` | mid | +0pp [+0pp, +0pp] | – | $-0.6457 [$-0.7443, $-0.5494] * | -1851 [-4193, +34] | -0 [-0, -0] * | 100% |
| `cache_friendly` | strong | +0pp [+0pp, +0pp] | – | $-0.5648 [$-0.6481, $-0.4822] * | +565 [-264, +1231] | -0 [-0, -0] * | 100% |
| `cache_friendly` | weak | -1pp [-2pp, +0pp] | – | $-0.8485 [$-0.9687, $-0.7308] * | -5311 [-10657, -1018] * | -0 [-1, -0] * | 100% |
| `checkpointing` | mid | +0pp [+0pp, +0pp] | – | $+0.0028 [$+0.0009, $+0.0050] * | +6332 [+2069, +11564] * | -0 [-0, -0] * | 7% |
| `checkpointing` | strong | +0pp [+0pp, +0pp] | – | $+0.0037 [$+0.0017, $+0.0062] * | +6889 [+2897, +11663] * | -0 [-0, -0] * | 7% |
| `checkpointing` | weak | +2pp [+0pp, +5pp] | – | $+0.0025 [$+0.0008, $+0.0047] * | +5492 [+2240, +9528] * | -0 [-1, -0] * | 7% |
| `clear_before_compact` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `clear_before_compact` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `clear_before_compact` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `clear_old_tool_results` | mid | +0pp [+0pp, +0pp] | – | $+0.0003 [$-0.0001, $+0.0006] | -4884 [-8319, -1975] * | +0 [+0, +0] | 7% |
| `clear_old_tool_results` | strong | +0pp [+0pp, +0pp] | – | $+0.0006 [$+0.0002, $+0.0010] * | -3874 [-6582, -1551] * | +0 [+0, +0] | 7% |
| `clear_old_tool_results` | weak | +0pp [+0pp, +0pp] | – | $-0.0022 [$-0.0063, $+0.0000] | -9180 [-16129, -3562] * | -0 [-0, +0] | 7% |
| `compaction` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `compaction` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `compaction` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `concise_default` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `concise_default` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `concise_default` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `edit_lint` | mid | +5pp [+2pp, +9pp] * | – | $-0.0039 [$-0.0067, $-0.0015] * | -7502 [-12855, -3000] * | -1 [-1, -0] * | 5% |
| `edit_lint` | strong | +1pp [+0pp, +3pp] | – | $-0.0012 [$-0.0030, $+0.0000] | -2261 [-5999, +0] | -0 [-0, +0] | 1% |
| `edit_lint` | weak | +9pp [+5pp, +13pp] * | – | $-0.0034 [$-0.0056, $-0.0015] * | -6744 [-10856, -3014] * | -1 [-1, -0] * | 9% |
| `env_bootstrap` | mid | +0pp [+0pp, +0pp] | – | $+0.0001 [$-0.0002, $+0.0005] | +483 [-290, +1147] | -0 [-0, -0] * | 100% |
| `env_bootstrap` | strong | +0pp [+0pp, +0pp] | – | $+0.0004 [$+0.0002, $+0.0006] * | +744 [+411, +1097] * | -0 [-0, -0] * | 100% |
| `env_bootstrap` | weak | +0pp [+0pp, +0pp] | – | $+0.0007 [$+0.0004, $+0.0010] * | +1383 [+708, +2049] * | -0 [-0, -0] * | 100% |
| `episode_eviction` | mid | +5pp [+2pp, +9pp] * | – | $-0.0141 [$-0.0193, $-0.0091] * | -52669 [-68427, -37699] * | -1 [-1, -0] * | 31% |
| `episode_eviction` | strong | +1pp [+0pp, +3pp] | – | $-0.0121 [$-0.0168, $-0.0077] * | -45471 [-59485, -32105] * | -0 [-0, -0] * | 31% |
| `episode_eviction` | weak | +10pp [+5pp, +15pp] * | – | $-0.0178 [$-0.0249, $-0.0113] * | -66710 [-87924, -47324] * | -1 [-2, -0] * | 32% |
| `fuzzy_edit` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `injection_guard` | mid | -1pp [-3pp, +0pp] | – | $+0.0022 [$+0.0014, $+0.0031] * | +2813 [+1674, +3930] * | -0 [-0, +0] | 100% |
| `injection_guard` | strong | +0pp [+0pp, +0pp] | – | $+0.0027 [$+0.0020, $+0.0038] * | +2930 [+2383, +3476] * | -0 [-0, +0] | 100% |
| `injection_guard` | weak | -1pp [-2pp, +0pp] | – | $+0.0062 [$+0.0028, $+0.0114] * | +9351 [+3400, +18853] * | +0 [-0, +1] | 100% |
| `keep_errors` | mid | +9pp [+5pp, +14pp] * | – | $+0.0008 [$-0.0010, $+0.0026] | +2833 [+386, +5362] * | -1 [-2, -0] * | 60% |
| `keep_errors` | strong | +9pp [+4pp, +13pp] * | – | $-0.0018 [$-0.0034, $-0.0004] * | -1459 [-2993, -129] * | -2 [-2, -1] * | 36% |
| `keep_errors` | weak | +6pp [+0pp, +12pp] | – | $+0.0127 [$+0.0081, $+0.0181] * | +24293 [+16603, +34051] * | +0 [-0, +1] | 79% |
| `loop_detection` | mid | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0001, $+0.0000] | -88 [-298, +59] | -0 [-0, +0] | 11% |
| `loop_detection` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] * | +16 [+6, +27] * | +0 [+0, +0] | 7% |
| `loop_detection` | weak | +1pp [-1pp, +3pp] | – | $-0.0019 [$-0.0047, $+0.0003] | -4723 [-9480, -1191] * | -0 [-1, -0] * | 37% |
| `mcp_annotations_need_trust` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_annotations_need_trust` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_annotations_need_trust` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_description_lint` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_description_lint` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_description_lint` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_sanitize` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_sanitize` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `mcp_sanitize` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `notes_memory` | mid | +21pp [+15pp, +28pp] * | – | $-0.0537 [$-0.0754, $-0.0334] * | -97694 [-138872, -59736] * | -3 [-5, -1] * | 100% |
| `notes_memory` | strong | +20pp [+13pp, +27pp] * | – | $-0.0622 [$-0.0865, $-0.0392] * | -106478 [-150064, -65666] * | -3 [-5, -2] * | 100% |
| `notes_memory` | weak | +22pp [+15pp, +29pp] * | – | $-0.0392 [$-0.0574, $-0.0215] * | -80128 [-118267, -44380] * | -2 [-3, +0] | 100% |
| `parallel_subagents` | mid | +1pp [+0pp, +3pp] | – | $+0.0014 [$+0.0002, $+0.0033] * | +2045 [+930, +3098] * | -0 [-1, +0] | 100% |
| `parallel_subagents` | strong | +1pp [+0pp, +2pp] | – | $+0.0016 [$+0.0005, $+0.0032] * | +2289 [+1546, +3100] * | -0 [-0, +0] | 100% |
| `parallel_subagents` | weak | +2pp [+0pp, +5pp] | – | $+0.0049 [$+0.0015, $+0.0099] * | +7090 [+2743, +14599] * | +0 [-0, +1] | 100% |
| `parallel_tools` | mid | +9pp [+5pp, +14pp] * | – | $-0.0274 [$-0.0357, $-0.0190] * | -75487 [-95585, -55352] * | -8 [-10, -6] * | 100% |
| `parallel_tools` | strong | +7pp [+3pp, +11pp] * | – | $-0.0278 [$-0.0359, $-0.0197] * | -74058 [-93748, -54107] * | -8 [-10, -6] * | 100% |
| `parallel_tools` | weak | +16pp [+10pp, +23pp] * | – | $-0.0143 [$-0.0228, $-0.0061] * | -55084 [-74447, -36790] * | -7 [-9, -5] * | 100% |
| `permissions` | mid | +3pp [+1pp, +5pp] * | – | $+0.0000 [$+0.0000, $+0.0001] * | +31 [+0, +89] * | +0 [+0, +0] | 3% |
| `permissions` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `permissions` | weak | +3pp [+1pp, +7pp] * | – | $+0.0000 [$-0.0001, $+0.0001] | -31 [-312, +144] | +0 [+0, +0] * | 5% |
| `read_window` | mid | +7pp [+3pp, +11pp] * | – | $-0.2289 [$-0.3883, $-0.0886] * | -249139 [-423106, -96291] * | -19 [-33, -7] * | 79% |
| `read_window` | strong | +7pp [+3pp, +11pp] * | – | $-0.4082 [$-0.6816, $-0.1753] * | -438131 [-730413, -188974] * | -32 [-53, -13] * | 79% |
| `read_window` | weak | +7pp [+3pp, +11pp] * | – | $-0.1324 [$-0.2314, $-0.0460] * | -145780 [-254513, -50377] * | -12 [-22, -4] * | 79% |
| `repair_tool_args` | mid | +3pp [+1pp, +5pp] * | – | $-0.0062 [$-0.0080, $-0.0044] * | -12139 [-15715, -9023] * | -1 [-1, -1] * | 58% |
| `repair_tool_args` | strong | +0pp [+0pp, +0pp] | – | $-0.0008 [$-0.0012, $-0.0004] * | -1721 [-2697, -868] * | -0 [-0, -0] * | 12% |
| `repair_tool_args` | weak | +9pp [+3pp, +16pp] * | – | $-0.0176 [$-0.0231, $-0.0124] * | -34682 [-44721, -25338] * | -3 [-4, -2] * | 83% |
| `result_shaping` | mid | -1pp [-3pp, +0pp] | – | $+0.0002 [$+0.0001, $+0.0003] * | +179 [+80, +294] * | +0 [+0, +0] | 13% |
| `result_shaping` | strong | +0pp [+0pp, +0pp] | – | $+0.0002 [$+0.0001, $+0.0003] * | +162 [+66, +260] * | +0 [+0, +0] | 13% |
| `result_shaping` | weak | -1pp [-2pp, +0pp] | – | $+0.0031 [$+0.0001, $+0.0083] * | +5522 [-27, +15063] | +0 [-0, +1] | 11% |
| `retry_backoff` | mid | +47pp [+39pp, +55pp] * | – | $+0.0671 [$+0.0507, $+0.0842] * | +96393 [+73118, +120844] * | +9 [+7, +11] * | 53% |
| `retry_backoff` | strong | +38pp [+31pp, +46pp] * | – | $+0.0480 [$+0.0349, $+0.0626] * | +66543 [+48139, +86904] * | +6 [+5, +8] * | 41% |
| `retry_backoff` | weak | +48pp [+40pp, +56pp] * | – | $+0.1005 [$+0.0807, $+0.1218] * | +154424 [+124341, +185615] * | +14 [+12, +17] * | 66% |
| `skills` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `skills` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `skills` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `spill_to_file` | mid | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0001, $+0.0002] * | +220 [+148, +295] * | +0 [+0, +0] | 20% |
| `spill_to_file` | strong | +0pp [+0pp, +0pp] | – | $+0.0001 [$+0.0001, $+0.0002] * | +167 [+71, +257] * | +0 [+0, +0] | 20% |
| `spill_to_file` | weak | +0pp [+0pp, +0pp] | – | $+0.0001 [$-0.0000, $+0.0002] | +81 [-205, +282] | +0 [+0, +0] | 20% |
| `stale_edit_check` | mid | +4pp [+1pp, +7pp] * | – | $+0.0013 [$+0.0005, $+0.0023] * | +1506 [+569, +2648] * | +0 [+0, +1] * | 7% |
| `stale_edit_check` | strong | +4pp [+1pp, +7pp] * | – | $+0.0008 [$+0.0003, $+0.0015] * | +974 [+351, +1734] * | +0 [+0, +1] * | 7% |
| `stale_edit_check` | weak | +4pp [+1pp, +7pp] * | – | $+0.0015 [$+0.0005, $+0.0027] * | +1741 [+608, +3136] * | +1 [+0, +1] * | 7% |
| `strict_schema` | mid | +0pp [+0pp, +0pp] | – | $-0.0006 [$-0.0008, $-0.0004] * | -754 [-1065, -408] * | +0 [+0, +0] | 100% |
| `strict_schema` | strong | +0pp [+0pp, +0pp] | – | $-0.0007 [$-0.0009, $-0.0005] * | -695 [-1039, -316] * | +0 [+0, +0] | 100% |
| `strict_schema` | weak | +0pp [+0pp, +0pp] | – | $-0.0018 [$-0.0044, $-0.0003] * | -2262 [-6537, +191] | -0 [-0, +0] | 100% |
| `subagents` | mid | +3pp [+1pp, +7pp] * | – | $+0.0012 [$-0.0041, $+0.0058] | -4160 [-13892, +3543] | +0 [-0, +1] | 100% |
| `subagents` | strong | +1pp [+0pp, +2pp] | – | $+0.0037 [$+0.0024, $+0.0057] * | -485 [-5273, +3571] | +1 [+0, +1] * | 100% |
| `subagents` | weak | +5pp [+1pp, +9pp] * | – | $+0.0062 [$-0.0021, $+0.0141] | +3442 [-10370, +15780] | +1 [+0, +2] * | 100% |
| `todo_gate` | mid | +3pp [+1pp, +7pp] * | – | $+0.0089 [$+0.0020, $+0.0183] * | +14143 [+3178, +29151] * | +1 [+0, +2] * | 3% |
| `todo_gate` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `todo_gate` | weak | +3pp [+1pp, +7pp] * | – | $+0.0140 [$+0.0049, $+0.0251] * | +22873 [+7924, +41276] * | +1 [+0, +3] * | 7% |
| `todo_recitation` | mid | +5pp [+2pp, +9pp] * | – | $+0.0229 [$+0.0128, $+0.0351] * | +33314 [+17413, +53094] * | +2 [+1, +3] * | 100% |
| `todo_recitation` | strong | +3pp [+1pp, +7pp] * | – | $+0.0209 [$+0.0116, $+0.0317] * | +29546 [+14822, +47104] * | +1 [+1, +2] * | 100% |
| `todo_recitation` | weak | +6pp [+3pp, +10pp] * | – | $+0.0321 [$+0.0193, $+0.0461] * | +48724 [+29181, +71354] * | +3 [+2, +4] * | 100% |
| `tool_error_classes` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_error_classes` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_error_classes` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_examples` | mid | +1pp [+0pp, +2pp] | – | $-0.0009 [$-0.0024, $+0.0004] | -3020 [-6299, -127] * | -1 [-1, -0] * | 100% |
| `tool_examples` | strong | +1pp [+0pp, +2pp] | – | $+0.0020 [$+0.0011, $+0.0028] * | +2981 [+1529, +4281] * | -0 [-0, -0] * | 100% |
| `tool_examples` | weak | +4pp [+0pp, +9pp] | – | $-0.0063 [$-0.0098, $-0.0031] * | -10349 [-16981, -4163] * | -1 [-2, -1] * | 100% |
| `tool_output_cap` | mid | +0pp [+0pp, +0pp] | – | $-0.0156 [$-0.0240, $-0.0084] * | -8822 [-14243, -3930] * | +0 [+0, +0] | 20% |
| `tool_output_cap` | strong | +0pp [+0pp, +0pp] | – | $-0.0159 [$-0.0241, $-0.0086] * | -9332 [-14509, -4685] * | +0 [+0, +0] * | 20% |
| `tool_output_cap` | weak | -1pp [-2pp, +0pp] | – | $-0.0156 [$-0.0235, $-0.0088] * | -10672 [-16361, -5581] * | +0 [-0, +0] | 20% |
| `tool_search` | mid | +1pp [+0pp, +2pp] | – | $-0.0026 [$-0.0043, $-0.0011] * | -2593 [-4367, -1100] * | +0 [+0, +0] * | 7% |
| `tool_search` | strong | +0pp [+0pp, +0pp] | – | $-0.0024 [$-0.0041, $-0.0010] * | -2265 [-3791, -1002] * | +0 [+0, +0] * | 7% |
| `tool_search` | weak | +3pp [+1pp, +7pp] * | – | $-0.0038 [$-0.0065, $-0.0016] * | -5711 [-9974, -2228] * | -0 [-0, +0] | 7% |
| `tool_search_bm25` | mid | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0000, $-0.0000] * | -1 [-1, -0] * | +0 [+0, +0] | 7% |
| `tool_search_bm25` | strong | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0000, $-0.0000] * | -1 [-1, -0] * | +0 [+0, +0] | 7% |
| `tool_search_bm25` | weak | +0pp [+0pp, +0pp] | – | $-0.0000 [$-0.0000, $-0.0000] * | -1 [-1, -0] * | +0 [+0, +0] | 7% |
| `tool_search_namespaces` | mid | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_search_namespaces` | strong | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `tool_search_namespaces` | weak | +0pp [+0pp, +0pp] | – | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `verify_before_finish` | mid | +33pp [+26pp, +41pp] * | – | $+0.0498 [$+0.0363, $+0.0647] * | +72833 [+53440, +94049] * | +7 [+5, +9] * | 35% |
| `verify_before_finish` | strong | +19pp [+13pp, +25pp] * | – | $+0.0199 [$+0.0116, $+0.0297] * | +29635 [+17776, +43472] * | +3 [+2, +4] * | 19% |
| `verify_before_finish` | weak | +39pp [+31pp, +47pp] * | – | $+0.0900 [$+0.0708, $+0.1104] * | +144514 [+113742, +176971] * | +13 [+11, +16] * | 50% |
