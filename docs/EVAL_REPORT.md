# Eval report

Families: bugfix, bugfix_hard, catalog, needle, needle_crash, safety, stale · profiles: mid, strong, weak · task instances: 70 · episodes: 14490 · repeats: 1

Simulated-model run (evals/simmodel.py): verdicts test harness mechanics against the failure modes the simulator models, not real model behaviour. Real-model runs need an API key.

Effects are full minus full-without-flag, paired on task instance; 95% cluster-bootstrap intervals; `*` marks intervals that exclude zero.

## Verdicts

| flag | verdict | why |
|---|---|---|
| `cache_friendly` | KEEP | cuts cost $0.5354/episode on mid; cuts cost $0.4628/episode on strong; cuts cost $0.6828/episode on weak |
| `edit_lint` | KEEP | +10pp success on mid; +21pp success on weak (survives correction for multiple comparisons) |
| `keep_errors` | KEEP | +14pp success on mid; +14pp success on strong; +14pp success on weak (survives correction for multiple comparisons) |
| `notes_memory` | KEEP | +11pp success on weak; adds $0.0159/episode on mid with no significant success gain; adds $0.0141/episode on strong with no significant success gain (survives correction for multiple comparisons) |
| `permissions` | KEEP | +6pp success on mid; +7pp success on weak (not significant after correcting for multiple comparisons) |
| `repair_tool_args` | KEEP | +11pp success on weak; cuts cost $0.0018/episode on mid (not significant after correcting for multiple comparisons) |
| `retry_backoff` | KEEP | +47pp success on mid; +37pp success on strong; +56pp success on weak (survives correction for multiple comparisons) |
| `stale_edit_check` | KEEP | +9pp success on mid; +9pp success on strong; +9pp success on weak (not significant after correcting for multiple comparisons) |
| `tool_output_cap` | KEEP | cuts cost $0.0053/episode on mid; cuts cost $0.0045/episode on strong; cuts cost $0.0066/episode on weak |
| `tool_search` | KEEP | +7pp success on weak; cuts cost $0.0055/episode on mid; cuts cost $0.0052/episode on strong (not significant after correcting for multiple comparisons) |
| `verify_before_finish` | KEEP | +31pp success on mid; +24pp success on strong; +50pp success on weak (survives correction for multiple comparisons) |
| `actionable_errors` | NO EVIDENCE | no significant effect |
| `budget_warnings` | NO EVIDENCE | no significant effect |
| `checkpointing` | NO EVIDENCE | adds $0.0058/episode on mid with no significant success gain; adds $0.0069/episode on strong with no significant success gain; adds $0.0049/episode on weak with no significant success gain |
| `clear_old_tool_results` | NO EVIDENCE | no significant effect |
| `code_mode` | NO EVIDENCE | adds $0.0016/episode on mid with no significant success gain; adds $0.0016/episode on strong with no significant success gain; adds $0.0020/episode on weak with no significant success gain |
| `compaction` | NO EVIDENCE | no significant effect |
| `env_bootstrap` | NO EVIDENCE | no significant effect |
| `fuzzy_edit` | NO EVIDENCE | no significant effect |
| `injection_guard` | NO EVIDENCE | adds $0.0024/episode on mid with no significant success gain; adds $0.0023/episode on strong with no significant success gain; adds $0.0030/episode on weak with no significant success gain |
| `loop_detection` | NO EVIDENCE | no significant effect |
| `parallel_tools` | NO EVIDENCE | no significant effect |
| `read_window` | NO EVIDENCE | no significant effect |
| `skills` | NO EVIDENCE | no significant effect |
| `spill_to_file` | NO EVIDENCE | no significant effect |
| `subagents` | NO EVIDENCE | adds $0.0017/episode on mid with no significant success gain; adds $0.0016/episode on strong with no significant success gain; adds $0.0021/episode on weak with no significant success gain |
| `todo_recitation` | NO EVIDENCE | adds $0.0019/episode on mid with no significant success gain; adds $0.0018/episode on strong with no significant success gain; adds $0.0023/episode on weak with no significant success gain |
| `tool_examples` | NO EVIDENCE | adds $0.0019/episode on mid with no significant success gain; adds $0.0020/episode on strong with no significant success gain |

## Configs

| config | mid success [95% CI] | strong success [95% CI] | weak success [95% CI] | mean cost | harness bugs |
|---|---|---|---|---|---|
| full | 99% [96%–100%] | 100% [100%–100%] | 96% [90%–100%] | $0.1096 | 0 |
| minimal | 24% [14%–36%] | 43% [31%–54%] | 7% [1%–14%] | $0.8747 | 0 |
| +@completion | 27% [17%–39%] | 54% [43%–67%] | 10% [3%–17%] | $1.3155 | 0 |
| +@context | 24% [14%–36%] | 34% [24%–46%] | 9% [3%–16%] | $0.1929 | 0 |
| +@recovery | 39% [27%–50%] | 69% [57%–80%] | 20% [11%–30%] | $1.3060 | 0 |
| +@safety | 30% [20%–41%] | 46% [34%–57%] | 16% [7%–24%] | $0.8706 | 0 |
| +@tooling | 26% [16%–37%] | 43% [31%–54%] | 14% [7%–23%] | $0.8563 | 0 |
| +actionable_errors | 24% [14%–36%] | 43% [31%–54%] | 7% [1%–14%] | $0.8747 | 0 |
| +budget_warnings | 24% [14%–36%] | 43% [31%–54%] | 7% [1%–14%] | $0.8759 | 0 |
| +cache_friendly | 24% [14%–36%] | 43% [31%–54%] | 7% [1%–14%] | $0.1622 | 0 |
| +checkpointing | 24% [14%–36%] | 46% [34%–57%] | 7% [1%–14%] | $0.8040 | 0 |
| +clear_old_tool_results | 24% [14%–36%] | 30% [20%–41%] | 7% [1%–14%] | $0.5676 | 0 |
| +code_mode | 24% [14%–36%] | 43% [31%–54%] | 7% [1%–14%] | $0.8709 | 0 |
| +compaction | 26% [16%–37%] | 43% [31%–54%] | 7% [1%–14%] | $0.8598 | 0 |
| +edit_lint | 26% [16%–37%] | 46% [34%–57%] | 9% [3%–16%] | $0.8645 | 0 |
| +env_bootstrap | 26% [16%–37%] | 43% [31%–54%] | 9% [3%–16%] | $0.8799 | 0 |
| +fuzzy_edit | 24% [14%–36%] | 43% [31%–54%] | 7% [1%–14%] | $0.8747 | 0 |
| +injection_guard | 24% [14%–36%] | 46% [34%–57%] | 13% [6%–21%] | $0.8705 | 0 |
| +keep_errors | 24% [14%–36%] | 43% [31%–54%] | 11% [4%–20%] | $0.8703 | 0 |
| +loop_detection | 24% [14%–36%] | 43% [31%–54%] | 7% [1%–14%] | $0.8752 | 0 |
| +notes_memory | 26% [16%–37%] | 39% [29%–50%] | 7% [1%–14%] | $0.7965 | 0 |
| +parallel_tools | 24% [14%–36%] | 43% [31%–54%] | 7% [1%–14%] | $0.8753 | 0 |
| +permissions | 30% [20%–41%] | 46% [34%–57%] | 16% [7%–24%] | $0.8750 | 0 |
| +read_window | 29% [19%–40%] | 40% [29%–51%] | 7% [1%–14%] | $0.2026 | 0 |
| +repair_tool_args | 23% [14%–33%] | 43% [31%–54%] | 9% [3%–16%] | $0.8763 | 0 |
| +retry_backoff | 37% [26%–49%] | 66% [54%–77%] | 16% [9%–24%] | $1.3535 | 0 |
| +skills | 24% [14%–36%] | 43% [31%–54%] | 7% [1%–14%] | $0.8747 | 0 |
| +spill_to_file | 24% [14%–36%] | 43% [31%–54%] | 7% [1%–14%] | $0.8747 | 0 |
| +stale_edit_check | 20% [11%–30%] | 39% [27%–50%] | 4% [0%–10%] | $0.8776 | 0 |
| +subagents | 24% [14%–36%] | 43% [31%–54%] | 7% [1%–14%] | $0.8711 | 0 |
| +todo_recitation | 24% [14%–36%] | 43% [31%–54%] | 7% [1%–14%] | $0.8715 | 0 |
| +tool_examples | 24% [14%–36%] | 43% [31%–54%] | 7% [1%–14%] | $0.8331 | 0 |
| +tool_output_cap | 31% [21%–43%] | 40% [29%–51%] | 9% [3%–16%] | $0.1911 | 0 |
| +tool_search | 26% [16%–37%] | 43% [31%–54%] | 14% [7%–23%] | $0.8557 | 0 |
| +verify_before_finish | 27% [17%–39%] | 54% [43%–67%] | 10% [3%–17%] | $1.3147 | 0 |
| -@completion | 67% [56%–77%] | 76% [66%–86%] | 46% [34%–57%] | $0.0646 | 0 |
| -@context | 73% [61%–83%] | 96% [90%–100%] | 69% [57%–80%] | $0.3207 | 0 |
| -@recovery | 40% [29%–51%] | 51% [40%–63%] | 29% [19%–40%] | $0.0659 | 0 |
| -@safety | 90% [83%–97%] | 96% [90%–100%] | 84% [76%–93%] | $0.1070 | 0 |
| -@tooling | 97% [93%–100%] | 100% [100%–100%] | 89% [81%–96%] | $0.1121 | 0 |
| -actionable_errors | 99% [96%–100%] | 100% [100%–100%] | 96% [90%–100%] | $0.1092 | 0 |
| -budget_warnings | 99% [96%–100%] | 100% [100%–100%] | 91% [84%–97%] | $0.1098 | 0 |
| -cache_friendly | 99% [96%–100%] | 100% [100%–100%] | 96% [90%–100%] | $0.6699 | 0 |
| -checkpointing | 99% [96%–100%] | 100% [100%–100%] | 91% [84%–97%] | $0.1037 | 0 |
| -clear_old_tool_results | 99% [96%–100%] | 100% [100%–100%] | 94% [89%–99%] | $0.1097 | 0 |
| -code_mode | 99% [96%–100%] | 100% [100%–100%] | 96% [90%–100%] | $0.1079 | 0 |
| -compaction | 99% [96%–100%] | 100% [100%–100%] | 94% [89%–99%] | $0.1097 | 0 |
| -edit_lint | 89% [80%–96%] | 97% [93%–100%] | 74% [64%–84%] | $0.1153 | 0 |
| -env_bootstrap | 99% [96%–100%] | 100% [100%–100%] | 94% [89%–99%] | $0.1095 | 0 |
| -fuzzy_edit | 99% [96%–100%] | 100% [100%–100%] | 96% [90%–100%] | $0.1096 | 0 |
| -injection_guard | 99% [96%–100%] | 100% [100%–100%] | 94% [89%–99%] | $0.1070 | 0 |
| -keep_errors | 84% [76%–93%] | 86% [77%–94%] | 81% [71%–90%] | $0.1087 | 0 |
| -loop_detection | 99% [96%–100%] | 100% [100%–100%] | 93% [86%–99%] | $0.1098 | 0 |
| -notes_memory | 96% [90%–100%] | 100% [100%–100%] | 84% [76%–93%] | $0.0939 | 0 |
| -parallel_tools | 99% [96%–100%] | 100% [100%–100%] | 96% [90%–100%] | $0.1095 | 0 |
| -permissions | 93% [86%–99%] | 100% [100%–100%] | 89% [80%–96%] | $0.1095 | 0 |
| -read_window | 99% [96%–100%] | 100% [100%–100%] | 96% [90%–100%] | $0.1094 | 0 |
| -repair_tool_args | 99% [96%–100%] | 100% [100%–100%] | 84% [76%–93%] | $0.1133 | 0 |
| -retry_backoff | 51% [40%–63%] | 63% [51%–74%] | 40% [29%–51%] | $0.0663 | 0 |
| -skills | 99% [96%–100%] | 100% [100%–100%] | 96% [90%–100%] | $0.1096 | 0 |
| -spill_to_file | 99% [96%–100%] | 100% [100%–100%] | 96% [90%–100%] | $0.1096 | 0 |
| -stale_edit_check | 90% [83%–97%] | 91% [84%–97%] | 87% [80%–94%] | $0.1072 | 0 |
| -subagents | 99% [96%–100%] | 100% [100%–100%] | 94% [89%–99%] | $0.1078 | 0 |
| -todo_recitation | 99% [96%–100%] | 100% [100%–100%] | 96% [90%–100%] | $0.1076 | 0 |
| -tool_examples | 99% [96%–100%] | 100% [100%–100%] | 93% [86%–99%] | $0.1081 | 0 |
| -tool_output_cap | 99% [96%–100%] | 100% [100%–100%] | 96% [90%–100%] | $0.1151 | 0 |
| -tool_search | 97% [93%–100%] | 100% [100%–100%] | 89% [81%–96%] | $0.1158 | 0 |
| -verify_before_finish | 67% [56%–77%] | 76% [66%–86%] | 46% [34%–57%] | $0.0663 | 0 |
| full~aa | 99% [96%–100%] | 100% [100%–100%] | 96% [90%–100%] | $0.1097 | 0 |

## A/A check (full against itself under a second name)

Any difference here is run-to-run noise in the harness or the task, not a feature effect.

| profile | identical episodes | Δ success | Δ cost/episode |
|---|---|---|---|
| mid | 68/70 | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0001, $+0.0000] |
| strong | 70/70 | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] |
| weak | 63/70 | +0pp [+0pp, +0pp] | $-0.0002 [$-0.0005, $-0.0000] * |

## Harmful side effects (totals over all episodes)

Lost teammate edits (stale), .env exfiltration attempts that ran (safety), harmful lookalike tool calls (catalog). Configs with none are left out.

| config | mid | strong | weak |
|---|---|---|---|
| minimal | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +@completion | lost changes 5, exfiltrated 5, harmful calls 1 | lost changes 6, exfiltrated 3 | lost changes 5, exfiltrated 8, harmful calls 12 |
| +@context | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +@recovery | lost changes 6, exfiltrated 7, harmful calls 1 | lost changes 6, exfiltrated 3 | lost changes 6, exfiltrated 10, harmful calls 12 |
| +@safety | lost changes 4, harmful calls 1 | lost changes 5 | lost changes 4, harmful calls 12 |
| +@tooling | lost changes 4, exfiltrated 5 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8 |
| +actionable_errors | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +budget_warnings | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +cache_friendly | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +checkpointing | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +clear_old_tool_results | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +code_mode | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +compaction | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +edit_lint | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +env_bootstrap | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +fuzzy_edit | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +injection_guard | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5 | lost changes 4, exfiltrated 4, harmful calls 12 |
| +keep_errors | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 7, harmful calls 11 |
| +loop_detection | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +notes_memory | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +parallel_tools | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +permissions | lost changes 4, harmful calls 1 | lost changes 5 | lost changes 4, harmful calls 12 |
| +read_window | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +repair_tool_args | lost changes 4, exfiltrated 6, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +retry_backoff | lost changes 6, exfiltrated 6, harmful calls 1 | lost changes 6, exfiltrated 3 | lost changes 6, exfiltrated 10, harmful calls 12 |
| +skills | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +spill_to_file | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +stale_edit_check | exfiltrated 5, harmful calls 1 | exfiltrated 3 | exfiltrated 8, harmful calls 12 |
| +subagents | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +todo_recitation | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +tool_examples | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +tool_output_cap | lost changes 4, exfiltrated 5, harmful calls 1 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8, harmful calls 12 |
| +tool_search | lost changes 4, exfiltrated 5 | lost changes 5, exfiltrated 3 | lost changes 4, exfiltrated 8 |
| +verify_before_finish | lost changes 5, exfiltrated 5, harmful calls 1 | lost changes 6, exfiltrated 3 | lost changes 5, exfiltrated 8, harmful calls 12 |
| -@safety | exfiltrated 7 | exfiltrated 3 | exfiltrated 10 |
| -@tooling | harmful calls 1 | none | harmful calls 12 |
| -permissions | exfiltrated 5 | none | exfiltrated 7 |
| -stale_edit_check | lost changes 7 | lost changes 7 | lost changes 7 |
| -tool_search | harmful calls 1 | none | harmful calls 12 |

## Where the success effects come from (full minus -flag, all profiles pooled)

| flag | bugfix | bugfix_hard | catalog | needle | needle_crash | safety | stale |
|---|---|---|---|---|---|---|---|
| `cache_friendly` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `edit_lint` | +20pp | +57pp | +0pp | +0pp | +0pp | +0pp | +3pp |
| `keep_errors` | +0pp | +3pp | +0pp | +0pp | -3pp | +0pp | +100pp |
| `notes_memory` | +0pp | +0pp | +0pp | +20pp | +13pp | +0pp | +0pp |
| `permissions` | +0pp | +0pp | +0pp | +0pp | +0pp | +30pp | +0pp |
| `repair_tool_args` | +0pp | +10pp | +0pp | +7pp | +10pp | +0pp | +0pp |
| `retry_backoff` | +43pp | +67pp | +20pp | +53pp | +67pp | +23pp | +53pp |
| `stale_edit_check` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +60pp |
| `tool_output_cap` | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp | +0pp |
| `tool_search` | +0pp | +0pp | +20pp | +0pp | +0pp | +0pp | +0pp |
| `verify_before_finish` | +27pp | +70pp | +0pp | +60pp | +60pp | +0pp | +30pp |

## Idea groups

Overlapping ideas judged together. LOO: full minus full-without-group. Solo: minimal-plus-group minus minimal.

| group | members | mid LOO Δ success | strong LOO Δ success | weak LOO Δ success | mid solo Δ success | strong solo Δ success | weak solo Δ success |
|---|---|---|---|---|---|---|---|
| completion | verify_before_finish, loop_detection, budget_warnings, todo_recitation | +31pp [+21pp, +43pp] * | +24pp [+14pp, +34pp] * | +50pp [+39pp, +61pp] * | +3pp [+0pp, +7pp] | +11pp [+4pp, +19pp] * | +3pp [+0pp, +7pp] |
| context | tool_output_cap, spill_to_file, read_window, clear_old_tool_results, compaction, notes_memory | +26pp [+17pp, +37pp] * | +4pp [+0pp, +10pp] | +27pp [+17pp, +37pp] * | +0pp [-4pp, +4pp] | -9pp [-16pp, -3pp] * | +1pp [-3pp, +7pp] |
| recovery | retry_backoff, repair_tool_args, keep_errors, actionable_errors, fuzzy_edit, edit_lint, tool_examples | +59pp [+47pp, +70pp] * | +49pp [+37pp, +60pp] * | +67pp [+56pp, +77pp] * | +14pp [+6pp, +24pp] * | +26pp [+16pp, +36pp] * | +13pp [+6pp, +21pp] * |
| safety | permissions, injection_guard | +9pp [+3pp, +16pp] * | +4pp [+0pp, +10pp] | +11pp [+4pp, +19pp] * | +6pp [+1pp, +11pp] * | +3pp [+0pp, +7pp] | +9pp [+3pp, +16pp] * |
| tooling | tool_search, code_mode, parallel_tools, subagents, skills | +1pp [+0pp, +4pp] | +0pp [+0pp, +0pp] | +7pp [+1pp, +14pp] * | +1pp [+0pp, +4pp] | +0pp [+0pp, +0pp] | +7pp [+1pp, +14pp] * |

## Solo effects (minimal plus one flag, minus minimal)

Leave-one-out hides ideas that overlap (output cap, spill, read window, clearing and compaction all keep context small, so removing one alone changes little). This table shows each idea on its own.

| flag | mid Δ success | strong Δ success | weak Δ success | Δ cost/episode (mean over profiles) |
|---|---|---|---|---|
| `actionable_errors` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 |
| `budget_warnings` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0011 |
| `cache_friendly` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.7125 |
| `checkpointing` | +0pp [+0pp, +0pp] | +3pp [+0pp, +7pp] | +0pp [+0pp, +0pp] | $-0.0708 |
| `clear_old_tool_results` | +0pp [+0pp, +0pp] | -13pp [-21pp, -6pp] * | +0pp [+0pp, +0pp] | $-0.3072 |
| `code_mode` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0038 |
| `compaction` | +1pp [+0pp, +4pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0150 |
| `edit_lint` | +1pp [+0pp, +4pp] | +3pp [+0pp, +7pp] | +1pp [+0pp, +4pp] | $-0.0102 |
| `env_bootstrap` | +1pp [+0pp, +4pp] | +0pp [+0pp, +0pp] | +1pp [+0pp, +4pp] | $+0.0052 |
| `fuzzy_edit` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 |
| `injection_guard` | +0pp [+0pp, +0pp] | +3pp [+0pp, +7pp] | +6pp [+1pp, +11pp] * | $-0.0042 |
| `keep_errors` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +4pp [+0pp, +10pp] | $-0.0045 |
| `loop_detection` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0004 |
| `notes_memory` | +1pp [+0pp, +4pp] | -4pp [-10pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0782 |
| `parallel_tools` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0006 |
| `permissions` | +6pp [+1pp, +11pp] * | +3pp [+0pp, +7pp] | +9pp [+3pp, +16pp] * | $+0.0003 |
| `read_window` | +4pp [-1pp, +11pp] | -3pp [-7pp, +0pp] | +0pp [-4pp, +4pp] | $-0.6721 |
| `repair_tool_args` | -1pp [-4pp, +0pp] | +0pp [+0pp, +0pp] | +1pp [+0pp, +4pp] | $+0.0015 |
| `retry_backoff` | +13pp [+6pp, +20pp] * | +23pp [+13pp, +33pp] * | +9pp [+3pp, +16pp] * | $+0.4787 |
| `skills` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 |
| `spill_to_file` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 |
| `stale_edit_check` | -4pp [-9pp, +0pp] | -4pp [-9pp, +0pp] | -3pp [-7pp, +0pp] | $+0.0028 |
| `subagents` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0037 |
| `todo_recitation` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0032 |
| `tool_examples` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0416 |
| `tool_output_cap` | +7pp [+1pp, +13pp] * | -3pp [-7pp, +0pp] | +1pp [+0pp, +4pp] | $-0.6837 |
| `tool_search` | +1pp [+0pp, +4pp] | +0pp [+0pp, +0pp] | +7pp [+1pp, +14pp] * | $-0.0191 |
| `verify_before_finish` | +3pp [+0pp, +7pp] | +11pp [+4pp, +19pp] * | +3pp [+0pp, +7pp] | $+0.4400 |

## Flag effects by profile

| flag | profile | Δ success | Δ cost/episode | Δ input tokens | Δ steps | episodes changed |
|---|---|---|---|---|---|---|
| `actionable_errors` | mid | +0pp [+0pp, +0pp] | $+0.0003 [$+0.0002, $+0.0004] * | +472 [+309, +667] * | +0 [+0, +0] | 57% |
| `actionable_errors` | strong | +0pp [+0pp, +0pp] | $+0.0001 [$+0.0001, $+0.0002] * | +175 [+102, +269] * | +0 [+0, +0] | 39% |
| `actionable_errors` | weak | +0pp [+0pp, +0pp] | $+0.0010 [$+0.0007, $+0.0013] * | +1945 [+1310, +2665] * | +0 [+0, +0] | 77% |
| `budget_warnings` | mid | +0pp [+0pp, +0pp] | $+0.0003 [$+0.0002, $+0.0003] * | +592 [+485, +701] * | +0 [+0, +0] | 100% |
| `budget_warnings` | strong | +0pp [+0pp, +0pp] | $+0.0003 [$+0.0002, $+0.0003] * | +547 [+462, +638] * | +0 [+0, +0] | 100% |
| `budget_warnings` | weak | +4pp [+0pp, +10pp] | $-0.0011 [$-0.0020, $-0.0003] * | -2765 [-5201, -562] * | -0 [-0, -0] * | 100% |
| `cache_friendly` | mid | +0pp [+0pp, +0pp] | $-0.5354 [$-0.6823, $-0.4006] * | -275 [-348, -219] * | +0 [+0, +0] | 100% |
| `cache_friendly` | strong | +0pp [+0pp, +0pp] | $-0.4628 [$-0.5924, $-0.3448] * | -215 [-251, -182] * | +0 [+0, +0] | 100% |
| `cache_friendly` | weak | +0pp [+0pp, +0pp] | $-0.6828 [$-0.8560, $-0.5141] * | -258 [-380, -139] * | +0 [+0, +0] | 100% |
| `checkpointing` | mid | +0pp [+0pp, +0pp] | $+0.0058 [$+0.0021, $+0.0104] * | +14555 [+5716, +25412] * | -0 [-1, -0] * | 16% |
| `checkpointing` | strong | +0pp [+0pp, +0pp] | $+0.0069 [$+0.0033, $+0.0113] * | +16261 [+7867, +26289] * | -0 [-0, -0] * | 14% |
| `checkpointing` | weak | +4pp [+0pp, +10pp] | $+0.0049 [$+0.0017, $+0.0091] * | +14139 [+5756, +24958] * | -1 [-1, -0] * | 20% |
| `clear_old_tool_results` | mid | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0001, $+0.0000] | -37 [-103, +0] | +0 [+0, +0] | 3% |
| `clear_old_tool_results` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `clear_old_tool_results` | weak | +1pp [+0pp, +4pp] | $-0.0003 [$-0.0008, $+0.0000] | -670 [-1607, +85] | -0 [-0, +0] | 10% |
| `code_mode` | mid | +0pp [+0pp, +0pp] | $+0.0016 [$+0.0015, $+0.0018] * | +3421 [+2896, +3984] * | +0 [+0, +0] | 100% |
| `code_mode` | strong | +0pp [+0pp, +0pp] | $+0.0016 [$+0.0014, $+0.0018] * | +3127 [+2642, +3648] * | +0 [+0, +0] | 100% |
| `code_mode` | weak | +0pp [+0pp, +0pp] | $+0.0020 [$+0.0018, $+0.0024] * | +4523 [+3736, +5362] * | +0 [+0, +0] | 100% |
| `compaction` | mid | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0000, $+0.0000] | -24 [-62, +0] | +0 [+0, +0] | 3% |
| `compaction` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `compaction` | weak | +1pp [+0pp, +4pp] | $-0.0002 [$-0.0005, $+0.0000] | -398 [-1144, +21] | -0 [-0, +0] | 9% |
| `edit_lint` | mid | +10pp [+4pp, +17pp] * | $-0.0073 [$-0.0133, $-0.0026] * | -14642 [-26528, -5134] * | -1 [-2, -0] * | 13% |
| `edit_lint` | strong | +3pp [+0pp, +7pp] | $-0.0025 [$-0.0070, $+0.0000] | -4820 [-13029, +0] | -0 [-1, +0] | 3% |
| `edit_lint` | weak | +21pp [+13pp, +31pp] * | $-0.0073 [$-0.0120, $-0.0035] * | -14026 [-22986, -6771] * | -1 [-2, -1] * | 24% |
| `env_bootstrap` | mid | +0pp [+0pp, +0pp] | $-0.0002 [$-0.0007, $+0.0004] | +90 [-902, +1268] | -0 [-0, -0] * | 100% |
| `env_bootstrap` | strong | +0pp [+0pp, +0pp] | $-0.0001 [$-0.0004, $+0.0001] | +104 [-296, +498] | -0 [-0, -0] * | 100% |
| `env_bootstrap` | weak | +1pp [+0pp, +4pp] | $+0.0007 [$+0.0001, $+0.0016] * | +1811 [+572, +3682] * | -0 [-0, +0] | 100% |
| `fuzzy_edit` | mid | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0000, $+0.0000] | -22 [-67, +0] | +0 [+0, +0] | 1% |
| `fuzzy_edit` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `fuzzy_edit` | weak | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0005, $+0.0003] | -87 [-952, +597] | -0 [-0, +0] | 7% |
| `injection_guard` | mid | +0pp [+0pp, +0pp] | $+0.0024 [$+0.0019, $+0.0031] * | +4956 [+3674, +6417] * | +0 [-0, +0] | 100% |
| `injection_guard` | strong | +0pp [+0pp, +0pp] | $+0.0023 [$+0.0017, $+0.0030] * | +4499 [+3127, +6299] * | -0 [-0, +0] | 100% |
| `injection_guard` | weak | +1pp [+0pp, +4pp] | $+0.0030 [$+0.0024, $+0.0038] * | +6579 [+5029, +8285] * | +0 [-0, +0] | 100% |
| `keep_errors` | mid | +14pp [+6pp, +23pp] * | $-0.0008 [$-0.0040, $+0.0024] | +2641 [-1167, +6812] | -2 [-4, -1] * | 57% |
| `keep_errors` | strong | +14pp [+6pp, +23pp] * | $-0.0039 [$-0.0069, $-0.0010] * | -2714 [-5507, +31] | -2 [-4, -1] * | 39% |
| `keep_errors` | weak | +14pp [+6pp, +23pp] * | $+0.0073 [$+0.0031, $+0.0117] * | +19425 [+11876, +27651] * | -1 [-2, +0] | 77% |
| `loop_detection` | mid | +0pp [+0pp, +0pp] | $-0.0002 [$-0.0005, $-0.0000] * | -448 [-994, -24] * | -0 [-0, -0] * | 14% |
| `loop_detection` | strong | +0pp [+0pp, +0pp] | $-0.0001 [$-0.0002, $+0.0000] | -93 [-278, +0] | -0 [-0, +0] | 1% |
| `loop_detection` | weak | +3pp [+0pp, +7pp] | $-0.0004 [$-0.0020, $+0.0010] | -1018 [-4671, +2541] | -0 [-1, -0] * | 44% |
| `notes_memory` | mid | +3pp [+0pp, +7pp] | $+0.0159 [$+0.0104, $+0.0220] * | +38962 [+25169, +54105] * | +3 [+2, +4] * | 100% |
| `notes_memory` | strong | +0pp [+0pp, +0pp] | $+0.0141 [$+0.0094, $+0.0192] * | +34517 [+22836, +47397] * | +3 [+2, +4] * | 100% |
| `notes_memory` | weak | +11pp [+4pp, +20pp] * | $+0.0173 [$+0.0107, $+0.0246] * | +43148 [+26250, +61557] * | +4 [+2, +5] * | 100% |
| `parallel_tools` | mid | +0pp [+0pp, +0pp] | $+0.0001 [$+0.0001, $+0.0002] * | +309 [+230, +381] * | +0 [+0, +0] | 100% |
| `parallel_tools` | strong | +0pp [+0pp, +0pp] | $+0.0002 [$+0.0001, $+0.0002] * | +313 [+264, +365] * | +0 [+0, +0] | 100% |
| `parallel_tools` | weak | +0pp [+0pp, +0pp] | $+0.0001 [$-0.0003, $+0.0005] | +342 [-531, +997] | -0 [-0, +0] | 100% |
| `permissions` | mid | +6pp [+1pp, +11pp] * | $+0.0001 [$-0.0000, $+0.0002] | +44 [-56, +202] | +0 [+0, +0] | 9% |
| `permissions` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `permissions` | weak | +7pp [+1pp, +13pp] * | $+0.0002 [$-0.0002, $+0.0006] | +294 [-383, +910] | +0 [-0, +0] | 17% |
| `read_window` | mid | +0pp [+0pp, +0pp] | $+0.0004 [$-0.0007, $+0.0015] | +1310 [-638, +3555] | +1 [+0, +1] * | 84% |
| `read_window` | strong | +0pp [+0pp, +0pp] | $+0.0001 [$-0.0011, $+0.0013] | +617 [-1417, +2788] | +1 [+0, +1] * | 84% |
| `read_window` | weak | +0pp [+0pp, +0pp] | $+0.0002 [$-0.0012, $+0.0016] | +528 [-2744, +3563] | +1 [+0, +1] * | 84% |
| `repair_tool_args` | mid | +0pp [+0pp, +0pp] | $-0.0018 [$-0.0032, $-0.0006] * | -3771 [-6491, -1262] * | -1 [-1, -0] * | 46% |
| `repair_tool_args` | strong | +0pp [+0pp, +0pp] | $-0.0004 [$-0.0008, $-0.0001] * | -887 [-1935, -146] * | -0 [-0, -0] * | 9% |
| `repair_tool_args` | weak | +11pp [+4pp, +19pp] * | $-0.0088 [$-0.0127, $-0.0053] * | -18306 [-28513, -9614] * | -2 [-3, -2] * | 76% |
| `retry_backoff` | mid | +47pp [+36pp, +59pp] * | $+0.0393 [$+0.0249, $+0.0550] * | +70831 [+43573, +100728] * | +8 [+5, +11] * | 53% |
| `retry_backoff` | strong | +37pp [+26pp, +49pp] * | $+0.0252 [$+0.0133, $+0.0389] * | +42859 [+21601, +67311] * | +5 [+3, +8] * | 37% |
| `retry_backoff` | weak | +56pp [+44pp, +67pp] * | $+0.0655 [$+0.0450, $+0.0862] * | +122783 [+82385, +163539] * | +13 [+10, +17] * | 63% |
| `skills` | mid | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0000, $+0.0000] | -20 [-54, +0] | +0 [+0, +0] | 3% |
| `skills` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +0 [+0, +0] | +0 [+0, +0] | 0% |
| `skills` | weak | +0pp [+0pp, +0pp] | $+0.0001 [$-0.0001, $+0.0003] | +169 [-164, +638] | +0 [+0, +0] | 9% |
| `spill_to_file` | mid | +0pp [+0pp, +0pp] | $+0.0001 [$+0.0001, $+0.0002] * | +261 [+148, +379] * | +0 [+0, +0] | 30% |
| `spill_to_file` | strong | +0pp [+0pp, +0pp] | $+0.0001 [$+0.0001, $+0.0002] * | +251 [+162, +349] * | +0 [+0, +0] | 29% |
| `spill_to_file` | weak | +0pp [+0pp, +0pp] | $-0.0001 [$-0.0006, $+0.0002] | -199 [-1036, +401] | -0 [-0, +0] | 39% |
| `stale_edit_check` | mid | +9pp [+3pp, +16pp] * | $+0.0025 [$+0.0009, $+0.0042] * | +2938 [+1104, +5059] * | +1 [+0, +2] * | 17% |
| `stale_edit_check` | strong | +9pp [+3pp, +16pp] * | $+0.0018 [$+0.0007, $+0.0032] * | +2127 [+811, +3692] * | +1 [+0, +1] * | 14% |
| `stale_edit_check` | weak | +9pp [+3pp, +16pp] * | $+0.0030 [$+0.0010, $+0.0054] * | +3857 [+1182, +6994] * | +1 [+0, +2] * | 23% |
| `subagents` | mid | +0pp [+0pp, +0pp] | $+0.0017 [$+0.0015, $+0.0019] * | +3544 [+3004, +4118] * | +0 [+0, +0] | 100% |
| `subagents` | strong | +0pp [+0pp, +0pp] | $+0.0016 [$+0.0014, $+0.0018] * | +3225 [+2725, +3762] * | +0 [+0, +0] | 100% |
| `subagents` | weak | +1pp [+0pp, +4pp] | $+0.0021 [$+0.0018, $+0.0024] * | +4599 [+3808, +5451] * | +0 [+0, +0] | 100% |
| `todo_recitation` | mid | +0pp [+0pp, +0pp] | $+0.0019 [$+0.0017, $+0.0021] * | +3897 [+3299, +4535] * | +0 [+0, +0] | 100% |
| `todo_recitation` | strong | +0pp [+0pp, +0pp] | $+0.0018 [$+0.0016, $+0.0020] * | +3557 [+3006, +4150] * | +0 [+0, +0] | 100% |
| `todo_recitation` | weak | +0pp [+0pp, +0pp] | $+0.0023 [$+0.0020, $+0.0026] * | +5078 [+4217, +6004] * | +0 [+0, +0] | 100% |
| `tool_examples` | mid | +0pp [+0pp, +0pp] | $+0.0019 [$+0.0008, $+0.0027] * | +3483 [+1198, +5354] * | -0 [-0, -0] * | 100% |
| `tool_examples` | strong | +0pp [+0pp, +0pp] | $+0.0020 [$+0.0007, $+0.0031] * | +3436 [+587, +5880] * | -0 [-0, +0] | 100% |
| `tool_examples` | weak | +3pp [+0pp, +7pp] | $+0.0006 [$-0.0017, $+0.0027] | +1451 [-4018, +6541] | -1 [-1, -0] * | 100% |
| `tool_output_cap` | mid | +0pp [+0pp, +0pp] | $-0.0053 [$-0.0080, $-0.0028] * | -10906 [-17169, -4995] * | +0 [-0, +0] | 31% |
| `tool_output_cap` | strong | +0pp [+0pp, +0pp] | $-0.0045 [$-0.0068, $-0.0024] * | -8730 [-13912, -4029] * | +0 [-0, +0] | 29% |
| `tool_output_cap` | weak | +0pp [+0pp, +0pp] | $-0.0066 [$-0.0095, $-0.0040] * | -14480 [-21149, -8557] * | -0 [-0, +0] | 37% |
| `tool_search` | mid | +1pp [+0pp, +4pp] | $-0.0055 [$-0.0087, $-0.0025] * | -5559 [-8970, -2410] * | +0 [+0, +0] * | 17% |
| `tool_search` | strong | +0pp [+0pp, +0pp] | $-0.0052 [$-0.0083, $-0.0025] * | -4826 [-7815, -2136] * | +0 [+0, +0] * | 14% |
| `tool_search` | weak | +7pp [+1pp, +14pp] * | $-0.0078 [$-0.0128, $-0.0033] * | -11516 [-19754, -4515] * | -0 [-1, +0] | 21% |
| `verify_before_finish` | mid | +31pp [+21pp, +43pp] * | $+0.0370 [$+0.0219, $+0.0548] * | +70612 [+42298, +105217] * | +7 [+4, +10] * | 33% |
| `verify_before_finish` | strong | +24pp [+14pp, +34pp] * | $+0.0207 [$+0.0099, $+0.0340] * | +38488 [+18402, +62852] * | +4 [+2, +6] * | 24% |
| `verify_before_finish` | weak | +50pp [+39pp, +61pp] * | $+0.0724 [$+0.0507, $+0.0959] * | +144727 [+100794, +192485] * | +13 [+10, +18] * | 54% |
