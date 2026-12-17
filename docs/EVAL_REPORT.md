# Eval report

Families: bugfix, needle, needle_crash · profiles: mid, strong, weak · task instances: 30 · episodes: 6120 · repeats: 1

Simulated-model run (evals/simmodel.py): verdicts test harness mechanics against the failure modes the simulator models, not real model behaviour. Real-model runs need an API key.

Effects are full minus full-without-flag, paired on task instance; 95% cluster-bootstrap intervals; `*` marks intervals that exclude zero.

## Verdicts

| flag | verdict | why |
|---|---|---|
| `cache_friendly` | KEEP | cuts cost $0.9734/episode on mid; cuts cost $0.9064/episode on strong; cuts cost $1.2266/episode on weak |
| `notes_memory` | KEEP | +30pp success on weak; adds $0.0357/episode on mid with no significant success gain; adds $0.0316/episode on strong with no significant success gain (survives correction for multiple comparisons) |
| `read_window` | KEEP | cuts cost $0.0030/episode on weak |
| `repair_tool_args` | KEEP | cuts cost $0.0034/episode on mid; cuts cost $0.0142/episode on weak |
| `retry_backoff` | KEEP | +53pp success on mid; +37pp success on strong; +60pp success on weak (survives correction for multiple comparisons) |
| `tool_output_cap` | KEEP | cuts cost $0.0122/episode on mid; cuts cost $0.0130/episode on strong; cuts cost $0.0164/episode on weak |
| `verify_before_finish` | KEEP | +37pp success on mid; +30pp success on strong; +60pp success on weak (survives correction for multiple comparisons) |
| `actionable_errors` | NO EVIDENCE | adds $0.0002/episode on mid with no significant success gain |
| `budget_warnings` | NO EVIDENCE | cost moves both ways: cuts cost $0.0034/episode on weak; adds $0.0027/episode on mid with no significant success gain; adds $0.0004/episode on strong with no significant success gain |
| `checkpointing` | NO EVIDENCE | adds $0.0159/episode on mid with no significant success gain; adds $0.0162/episode on strong with no significant success gain; adds $0.0150/episode on weak with no significant success gain |
| `clear_old_tool_results` | NO EVIDENCE | no significant effect |
| `code_mode` | NO EVIDENCE | adds $0.0046/episode on mid with no significant success gain; adds $0.0022/episode on strong with no significant success gain |
| `compaction` | NO EVIDENCE | no significant effect |
| `edit_lint` | NO EVIDENCE | no significant effect |
| `env_bootstrap` | NO EVIDENCE | no significant effect |
| `fuzzy_edit` | NO EVIDENCE | no significant effect |
| `injection_guard` | NO EVIDENCE | adds $0.0067/episode on mid with no significant success gain; adds $0.0066/episode on weak with no significant success gain |
| `keep_errors` | NO EVIDENCE | adds $0.0052/episode on mid with no significant success gain; adds $0.0008/episode on strong with no significant success gain; adds $0.0123/episode on weak with no significant success gain |
| `loop_detection` | NO EVIDENCE | no significant effect |
| `parallel_tools` | NO EVIDENCE | adds $0.0026/episode on mid with no significant success gain |
| `permissions` | NO EVIDENCE | no significant effect |
| `skills` | NO EVIDENCE | no significant effect |
| `spill_to_file` | NO EVIDENCE | adds $0.0027/episode on mid with no significant success gain; adds $0.0004/episode on weak with no significant success gain |
| `stale_edit_check` | NO EVIDENCE | no significant effect |
| `subagents` | NO EVIDENCE | adds $0.0024/episode on mid with no significant success gain; adds $0.0040/episode on weak with no significant success gain |
| `todo_recitation` | NO EVIDENCE | adds $0.0026/episode on mid with no significant success gain; adds $0.0025/episode on strong with no significant success gain |
| `tool_examples` | NO EVIDENCE | no significant effect |
| `tool_search` | NO EVIDENCE | no significant effect |

## Configs

| config | mid success [95% CI] | strong success [95% CI] | weak success [95% CI] | mean cost | harness bugs |
|---|---|---|---|---|---|
| full | 93% [83%–100%] | 97% [90%–100%] | 87% [73%–97%] | $0.1870 | 0 |
| minimal | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.9124 | 0 |
| +@completion | 13% [3%–27%] | 57% [40%–73%] | 3% [0%–10%] | $2.8779 | 0 |
| +@context | 13% [3%–27%] | 27% [13%–43%] | 7% [0%–17%] | $0.3292 | 0 |
| +@recovery | 27% [13%–43%] | 73% [57%–87%] | 20% [7%–37%] | $2.8488 | 0 |
| +@safety | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.8992 | 0 |
| +@tooling | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.9049 | 0 |
| +actionable_errors | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.9124 | 0 |
| +budget_warnings | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.9140 | 0 |
| +cache_friendly | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $0.3424 | 0 |
| +checkpointing | 13% [3%–27%] | 53% [37%–70%] | 3% [0%–10%] | $1.7473 | 0 |
| +clear_old_tool_results | 13% [3%–27%] | 17% [3%–30%] | 3% [0%–10%] | $1.1957 | 0 |
| +code_mode | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.8994 | 0 |
| +compaction | 17% [3%–30%] | 47% [30%–67%] | 3% [0%–10%] | $1.8775 | 0 |
| +edit_lint | 17% [3%–30%] | 50% [33%–67%] | 7% [0%–17%] | $1.9075 | 0 |
| +env_bootstrap | 17% [3%–30%] | 47% [30%–67%] | 7% [0%–17%] | $1.9151 | 0 |
| +fuzzy_edit | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.9124 | 0 |
| +injection_guard | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.8992 | 0 |
| +keep_errors | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.9107 | 0 |
| +loop_detection | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.9126 | 0 |
| +notes_memory | 17% [3%–33%] | 37% [20%–57%] | 3% [0%–10%] | $1.7263 | 0 |
| +parallel_tools | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.9133 | 0 |
| +permissions | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.9124 | 0 |
| +read_window | 23% [10%–40%] | 40% [23%–57%] | 3% [0%–10%] | $0.3556 | 0 |
| +repair_tool_args | 13% [3%–27%] | 47% [30%–67%] | 7% [0%–17%] | $1.9167 | 0 |
| +retry_backoff | 27% [13%–43%] | 70% [53%–87%] | 13% [3%–27%] | $2.9504 | 0 |
| +skills | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.9124 | 0 |
| +spill_to_file | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.9124 | 0 |
| +stale_edit_check | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.9124 | 0 |
| +subagents | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.8997 | 0 |
| +todo_recitation | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.9003 | 0 |
| +tool_examples | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.8113 | 0 |
| +tool_output_cap | 30% [13%–47%] | 40% [23%–57%] | 7% [0%–17%] | $0.3172 | 0 |
| +tool_search | 13% [3%–27%] | 47% [30%–67%] | 3% [0%–10%] | $1.9124 | 0 |
| +verify_before_finish | 13% [3%–27%] | 60% [43%–77%] | 3% [0%–10%] | $2.8795 | 0 |
| -@completion | 57% [40%–73%] | 67% [50%–83%] | 27% [13%–43%] | $0.1050 | 0 |
| -@context | 33% [17%–50%] | 83% [70%–97%] | 23% [10%–40%] | $0.6829 | 0 |
| -@recovery | 37% [20%–53%] | 53% [37%–70%] | 17% [3%–30%] | $0.1132 | 0 |
| -@safety | 93% [83%–100%] | 97% [90%–100%] | 83% [67%–97%] | $0.1829 | 0 |
| -@tooling | 93% [83%–100%] | 93% [83%–100%] | 87% [73%–97%] | $0.1827 | 0 |
| -actionable_errors | 93% [83%–100%] | 93% [83%–100%] | 90% [77%–100%] | $0.1866 | 0 |
| -budget_warnings | 97% [90%–100%] | 97% [90%–100%] | 83% [67%–97%] | $0.1871 | 0 |
| -cache_friendly | 100% [100%–100%] | 93% [83%–100%] | 87% [73%–97%] | $1.2225 | 0 |
| -checkpointing | 97% [90%–100%] | 97% [90%–100%] | 83% [70%–97%] | $0.1713 | 0 |
| -clear_old_tool_results | 97% [90%–100%] | 93% [83%–100%] | 87% [73%–97%] | $0.1870 | 0 |
| -code_mode | 97% [90%–100%] | 97% [90%–100%] | 90% [77%–100%] | $0.1831 | 0 |
| -compaction | 93% [83%–100%] | 97% [90%–100%] | 93% [83%–100%] | $0.1857 | 0 |
| -edit_lint | 93% [83%–100%] | 93% [83%–100%] | 77% [60%–90%] | $0.1897 | 0 |
| -env_bootstrap | 93% [83%–100%] | 93% [83%–100%] | 83% [67%–97%] | $0.1879 | 0 |
| -fuzzy_edit | 97% [90%–100%] | 93% [83%–100%] | 90% [77%–100%] | $0.1862 | 0 |
| -injection_guard | 97% [90%–100%] | 93% [83%–100%] | 90% [77%–100%] | $0.1820 | 0 |
| -keep_errors | 97% [90%–100%] | 97% [90%–100%] | 93% [83%–100%] | $0.1809 | 0 |
| -loop_detection | 97% [90%–100%] | 93% [83%–100%] | 87% [73%–97%] | $0.1864 | 0 |
| -notes_memory | 87% [73%–97%] | 97% [90%–100%] | 57% [37%–73%] | $0.1522 | 0 |
| -parallel_tools | 97% [90%–100%] | 93% [83%–100%] | 83% [67%–97%] | $0.1872 | 0 |
| -permissions | 93% [83%–100%] | 97% [90%–100%] | 93% [83%–100%] | $0.1859 | 0 |
| -read_window | 97% [90%–100%] | 97% [90%–100%] | 83% [67%–97%] | $0.1876 | 0 |
| -repair_tool_args | 93% [83%–100%] | 97% [90%–100%] | 73% [57%–90%] | $0.1931 | 0 |
| -retry_backoff | 40% [23%–57%] | 60% [43%–77%] | 27% [13%–43%] | $0.1132 | 0 |
| -skills | 97% [90%–100%] | 93% [83%–100%] | 87% [73%–97%] | $0.1871 | 0 |
| -spill_to_file | 97% [90%–100%] | 93% [83%–100%] | 87% [73%–97%] | $0.1867 | 0 |
| -stale_edit_check | 97% [90%–100%] | 93% [83%–100%] | 90% [77%–100%] | $0.1866 | 0 |
| -subagents | 93% [83%–100%] | 97% [90%–100%] | 90% [77%–100%] | $0.1841 | 0 |
| -todo_recitation | 93% [83%–100%] | 97% [90%–100%] | 90% [77%–100%] | $0.1836 | 0 |
| -tool_examples | 97% [90%–100%] | 97% [90%–100%] | 87% [73%–97%] | $0.1848 | 0 |
| -tool_output_cap | 93% [83%–100%] | 93% [83%–100%] | 83% [67%–97%] | $0.2008 | 0 |
| -tool_search | 93% [83%–100%] | 93% [83%–100%] | 93% [83%–100%] | $0.1865 | 0 |
| -verify_before_finish | 57% [40%–73%] | 67% [50%–83%] | 27% [13%–43%] | $0.1072 | 0 |

## Where the success effects come from (full minus -flag, all profiles pooled)

| flag | bugfix | needle | needle_crash |
|---|---|---|---|
| `cache_friendly` | -3pp | +0pp | +0pp |
| `notes_memory` | +3pp | +20pp | +13pp |
| `read_window` | +0pp | +0pp | +0pp |
| `repair_tool_args` | -3pp | +7pp | +10pp |
| `retry_backoff` | +30pp | +53pp | +67pp |
| `tool_output_cap` | +7pp | +0pp | +0pp |
| `verify_before_finish` | +7pp | +60pp | +60pp |

## Idea groups

Overlapping ideas judged together. LOO: full minus full-without-group. Solo: minimal-plus-group minus minimal.

| group | members | mid LOO Δ success | strong LOO Δ success | weak LOO Δ success | mid solo Δ success | strong solo Δ success | weak solo Δ success |
|---|---|---|---|---|---|---|---|
| completion | verify_before_finish, loop_detection, budget_warnings, todo_recitation | +37pp [+20pp, +57pp] * | +30pp [+13pp, +47pp] * | +60pp [+40pp, +77pp] * | +0pp [+0pp, +0pp] | +10pp [+0pp, +23pp] | +0pp [+0pp, +0pp] |
| context | tool_output_cap, spill_to_file, read_window, clear_old_tool_results, compaction, notes_memory | +60pp [+43pp, +77pp] * | +13pp [+3pp, +27pp] * | +63pp [+40pp, +83pp] * | +0pp [-10pp, +10pp] | -20pp [-33pp, -7pp] * | +3pp [-7pp, +17pp] |
| recovery | retry_backoff, repair_tool_args, keep_errors, actionable_errors, fuzzy_edit, edit_lint, tool_examples | +57pp [+40pp, +73pp] * | +43pp [+27pp, +60pp] * | +70pp [+53pp, +87pp] * | +13pp [+3pp, +27pp] * | +27pp [+13pp, +43pp] * | +17pp [+3pp, +30pp] * |
| safety | permissions, injection_guard | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +3pp [+0pp, +10pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] |
| tooling | tool_search, code_mode, parallel_tools, subagents, skills | +0pp [+0pp, +0pp] | +3pp [+0pp, +10pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] |

## Solo effects (minimal plus one flag, minus minimal)

Leave-one-out hides ideas that overlap (output cap, spill, read window, clearing and compaction all keep context small, so removing one alone changes little). This table shows each idea on its own.

| flag | mid Δ success | strong Δ success | weak Δ success | Δ cost/episode (mean over profiles) |
|---|---|---|---|---|
| `actionable_errors` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 |
| `budget_warnings` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0016 |
| `cache_friendly` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-1.5700 |
| `checkpointing` | +0pp [+0pp, +0pp] | +7pp [+0pp, +17pp] | +0pp [+0pp, +0pp] | $-0.1651 |
| `clear_old_tool_results` | +0pp [+0pp, +0pp] | -30pp [-47pp, -13pp] * | +0pp [+0pp, +0pp] | $-0.7167 |
| `code_mode` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0130 |
| `compaction` | +3pp [+0pp, +10pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0349 |
| `edit_lint` | +3pp [+0pp, +10pp] | +3pp [+0pp, +10pp] | +3pp [+0pp, +10pp] | $-0.0049 |
| `env_bootstrap` | +3pp [+0pp, +10pp] | +0pp [+0pp, +0pp] | +3pp [+0pp, +10pp] | $+0.0027 |
| `fuzzy_edit` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 |
| `injection_guard` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0132 |
| `keep_errors` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0017 |
| `loop_detection` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0002 |
| `notes_memory` | +3pp [+0pp, +10pp] | -10pp [-23pp, +0pp] | +0pp [+0pp, +0pp] | $-0.1862 |
| `parallel_tools` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0009 |
| `permissions` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 |
| `read_window` | +10pp [-3pp, +27pp] | -7pp [-17pp, +0pp] | +0pp [-10pp, +10pp] | $-1.5568 |
| `repair_tool_args` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +3pp [+0pp, +10pp] | $+0.0043 |
| `retry_backoff` | +13pp [+3pp, +27pp] * | +23pp [+10pp, +40pp] * | +10pp [+0pp, +23pp] | $+1.0380 |
| `skills` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 |
| `spill_to_file` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 |
| `stale_edit_check` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 |
| `subagents` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0127 |
| `todo_recitation` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.0121 |
| `tool_examples` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $-0.1011 |
| `tool_output_cap` | +17pp [+3pp, +30pp] * | -7pp [-17pp, +0pp] | +3pp [+0pp, +10pp] | $-1.5952 |
| `tool_search` | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | +0pp [+0pp, +0pp] | $+0.0000 |
| `verify_before_finish` | +0pp [+0pp, +0pp] | +13pp [+3pp, +27pp] * | +0pp [+0pp, +0pp] | $+0.9671 |

## Flag effects by profile

| flag | profile | Δ success | Δ cost/episode | Δ input tokens | Δ steps | episodes changed |
|---|---|---|---|---|---|---|
| `actionable_errors` | mid | +0pp [+0pp, +0pp] | $+0.0002 [$+0.0001, $+0.0004] * | +508 [+226, +831] * | +0 [+0, +0] | 53% |
| `actionable_errors` | strong | +3pp [+0pp, +10pp] | $-0.0023 [$-0.0072, $+0.0002] | -4080 [-12789, +370] | -1 [-2, +0] | 37% |
| `actionable_errors` | weak | -3pp [-13pp, +7pp] | $+0.0031 [$-0.0023, $+0.0095] | +6204 [-3831, +17951] | +1 [-1, +2] | 87% |
| `budget_warnings` | mid | -3pp [-10pp, +0pp] | $+0.0027 [$+0.0004, $+0.0074] * | +5301 [+834, +14097] * | +1 [+0, +2] | 100% |
| `budget_warnings` | strong | +0pp [+0pp, +0pp] | $+0.0004 [$+0.0003, $+0.0005] * | +893 [+747, +1042] * | +0 [+0, +0] | 100% |
| `budget_warnings` | weak | +3pp [+0pp, +10pp] | $-0.0034 [$-0.0073, $-0.0006] * | -7440 [-15275, -1050] * | -1 [-2, -0] * | 100% |
| `cache_friendly` | mid | -7pp [-17pp, +0pp] | $-0.9734 [$-1.1954, $-0.7515] * | +8356 [-386, +21482] | +1 [+0, +3] | 100% |
| `cache_friendly` | strong | +3pp [+0pp, +10pp] | $-0.9064 [$-1.0783, $-0.7269] * | -4661 [-13336, -302] * | -1 [-2, +0] | 100% |
| `cache_friendly` | weak | +0pp [-10pp, +10pp] | $-1.2266 [$-1.4855, $-0.9780] * | -452 [-8622, +7704] | -0 [-1, +1] | 100% |
| `checkpointing` | mid | -3pp [-10pp, +0pp] | $+0.0159 [$+0.0069, $+0.0258] * | +38392 [+17352, +61532] * | -0 [-1, +1] | 37% |
| `checkpointing` | strong | +0pp [-10pp, +10pp] | $+0.0162 [$+0.0051, $+0.0270] * | +38298 [+14606, +61930] * | -1 [-2, +1] | 40% |
| `checkpointing` | weak | +3pp [-13pp, +17pp] | $+0.0150 [$+0.0073, $+0.0246] * | +39761 [+20703, +62416] * | -1 [-2, +1] | 40% |
| `clear_old_tool_results` | mid | -3pp [-10pp, +0pp] | $+0.0024 [$-0.0000, $+0.0073] | +4307 [-53, +12975] | +1 [+0, +2] | 7% |
| `clear_old_tool_results` | strong | +3pp [+0pp, +10pp] | $-0.0024 [$-0.0073, $+0.0000] | -4325 [-12975, +0] | -1 [-2, +0] | 3% |
| `clear_old_tool_results` | weak | +0pp [-10pp, +10pp] | $+0.0001 [$-0.0043, $+0.0043] | +213 [-7963, +8358] | -0 [-1, +1] | 10% |
| `code_mode` | mid | -3pp [-10pp, +0pp] | $+0.0046 [$+0.0021, $+0.0093] * | +9561 [+4699, +18526] * | +1 [+0, +2] | 100% |
| `code_mode` | strong | +0pp [+0pp, +0pp] | $+0.0022 [$+0.0019, $+0.0025] * | +4848 [+4155, +5515] * | +0 [+0, +0] | 100% |
| `code_mode` | weak | -3pp [-13pp, +7pp] | $+0.0048 [$-0.0006, $+0.0111] | +10300 [+446, +22006] * | +1 [-1, +2] | 100% |
| `compaction` | mid | +0pp [+0pp, +0pp] | $-0.0000 [$-0.0000, $+0.0000] | -10 [-30, +0] | +0 [+0, +0] | 3% |
| `compaction` | strong | +0pp [+0pp, +0pp] | $+0.0000 [$+0.0000, $+0.0000] | +26 [+0, +77] | +0 [+0, +0] | 3% |
| `compaction` | weak | -7pp [-17pp, +0pp] | $+0.0037 [$+0.0000, $+0.0098] | +7010 [+0, +18304] | +1 [+0, +2] | 10% |
| `edit_lint` | mid | +0pp [-10pp, +10pp] | $+0.0001 [$-0.0069, $+0.0073] | +410 [-11748, +12977] | +0 [-2, +2] | 10% |
| `edit_lint` | strong | +3pp [+0pp, +10pp] | $-0.0023 [$-0.0069, $+0.0000] | -3953 [-11860, +0] | -0 [-2, +0] | 3% |
| `edit_lint` | weak | +10pp [+0pp, +23pp] | $-0.0059 [$-0.0134, $+0.0000] | -10160 [-22699, -42] * | -1 [-3, +0] | 17% |
| `env_bootstrap` | mid | +0pp [+0pp, +0pp] | $+0.0003 [$-0.0002, $+0.0007] | +1111 [+442, +1805] * | -0 [-0, -0] * | 100% |
| `env_bootstrap` | strong | +3pp [+0pp, +10pp] | $-0.0021 [$-0.0070, $+0.0006] | -3056 [-11796, +1636] | -1 [-2, -0] * | 100% |
| `env_bootstrap` | weak | +3pp [+0pp, +10pp] | $-0.0010 [$-0.0042, $+0.0008] | -1154 [-6783, +2197] | -1 [-1, -0] * | 100% |
| `fuzzy_edit` | mid | -3pp [-10pp, +0pp] | $+0.0023 [$+0.0000, $+0.0069] | +4380 [+0, +13140] | +1 [+0, +2] | 3% |
| `fuzzy_edit` | strong | +3pp [+0pp, +10pp] | $-0.0024 [$-0.0073, $+0.0000] | -4311 [-12975, +41] | -1 [-2, +0] | 7% |
| `fuzzy_edit` | weak | -3pp [-10pp, +0pp] | $+0.0024 [$+0.0000, $+0.0071] | +4307 [+0, +12902] | +1 [+0, +2] | 10% |
| `injection_guard` | mid | -3pp [-10pp, +0pp] | $+0.0067 [$+0.0038, $+0.0115] * | +13597 [+7797, +22853] * | +1 [+0, +2] | 100% |
| `injection_guard` | strong | +3pp [+0pp, +10pp] | $+0.0018 [$-0.0038, $+0.0052] | +4463 [-5878, +11241] | -1 [-2, +0] | 100% |
| `injection_guard` | weak | -3pp [-10pp, +0pp] | $+0.0066 [$+0.0040, $+0.0105] * | +14108 [+9104, +21288] * | +0 [-0, +1] | 100% |
| `keep_errors` | mid | -3pp [-10pp, +0pp] | $+0.0052 [$+0.0012, $+0.0112] * | +10316 [+2454, +21731] * | +1 [+0, +2] * | 53% |
| `keep_errors` | strong | +0pp [+0pp, +0pp] | $+0.0008 [$+0.0003, $+0.0014] * | +1556 [+526, +2771] * | +0 [+0, +0] | 37% |
| `keep_errors` | weak | -7pp [-17pp, +0pp] | $+0.0123 [$+0.0069, $+0.0184] * | +28608 [+16105, +43012] * | +2 [+1, +3] * | 87% |
| `loop_detection` | mid | -3pp [-10pp, +0pp] | $+0.0023 [$-0.0003, $+0.0073] | +4046 [-691, +13042] | +1 [-0, +2] | 10% |
| `loop_detection` | strong | +3pp [+0pp, +10pp] | $-0.0023 [$-0.0071, $+0.0002] | -4119 [-12639, +282] | -1 [-2, +0] | 7% |
| `loop_detection` | weak | +0pp [-13pp, +13pp] | $+0.0016 [$-0.0046, $+0.0085] | +2765 [-9759, +16846] | +0 [-1, +2] | 53% |
| `notes_memory` | mid | +7pp [+0pp, +17pp] | $+0.0357 [$+0.0263, $+0.0455] * | +88565 [+64810, +113314] * | +8 [+6, +10] * | 100% |
| `notes_memory` | strong | +0pp [+0pp, +0pp] | $+0.0316 [$+0.0237, $+0.0395] * | +78491 [+58540, +98285] * | +7 [+5, +9] * | 100% |
| `notes_memory` | weak | +30pp [+13pp, +47pp] * | $+0.0371 [$+0.0227, $+0.0517] * | +94521 [+59190, +131555] * | +8 [+5, +11] * | 100% |
| `parallel_tools` | mid | -3pp [-10pp, +0pp] | $+0.0026 [$+0.0002, $+0.0075] * | +4824 [+449, +13494] * | +1 [+0, +2] | 100% |
| `parallel_tools` | strong | +3pp [+0pp, +10pp] | $-0.0022 [$-0.0070, $+0.0002] | -3811 [-12460, +545] | -1 [-2, +0] | 100% |
| `parallel_tools` | weak | +3pp [+0pp, +10pp] | $-0.0013 [$-0.0043, $+0.0003] | -2122 [-7660, +690] | -0 [-1, +0] | 100% |
| `permissions` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$-0.0000, $+0.0001] | +20 [-53, +112] | +0 [+0, +0] | 7% |
| `permissions` | strong | +0pp [-10pp, +10pp] | $+0.0000 [$-0.0073, $+0.0074] | +356 [-12975, +14042] | -0 [-2, +2] | 7% |
| `permissions` | weak | -7pp [-17pp, +0pp] | $+0.0031 [$+0.0000, $+0.0079] | +5829 [+0, +14781] | +1 [+0, +2] | 7% |
| `read_window` | mid | -3pp [-10pp, +0pp] | $+0.0017 [$-0.0017, $+0.0074] | +3662 [-2536, +14256] | +1 [+0, +2] * | 97% |
| `read_window` | strong | +0pp [-10pp, +10pp] | $-0.0005 [$-0.0080, $+0.0071] | -271 [-14169, +13927] | +0 [-2, +2] | 97% |
| `read_window` | weak | +3pp [+0pp, +10pp] | $-0.0030 [$-0.0067, $-0.0001] * | -5716 [-12394, -341] * | -0 [-1, +1] | 97% |
| `repair_tool_args` | mid | +0pp [+0pp, +0pp] | $-0.0034 [$-0.0061, $-0.0006] * | -7526 [-13412, -1913] * | -1 [-2, -1] * | 77% |
| `repair_tool_args` | strong | +0pp [+0pp, +0pp] | $-0.0007 [$-0.0016, $+0.0000] | -1711 [-4135, +5] | -0 [-0, +0] | 13% |
| `repair_tool_args` | weak | +13pp [-7pp, +30pp] | $-0.0142 [$-0.0244, $-0.0035] * | -32754 [-56206, -8534] * | -3 [-5, -1] * | 90% |
| `retry_backoff` | mid | +53pp [+37pp, +70pp] * | $+0.0693 [$+0.0419, $+0.0996] * | +134928 [+81976, +193133] * | +12 [+8, +17] * | 67% |
| `retry_backoff` | strong | +37pp [+17pp, +57pp] * | $+0.0424 [$+0.0180, $+0.0703] * | +78388 [+34623, +128534] * | +7 [+3, +12] * | 43% |
| `retry_backoff` | weak | +60pp [+43pp, +77pp] * | $+0.1096 [$+0.0733, $+0.1461] * | +218147 [+145829, +290828] * | +20 [+14, +26] * | 77% |
| `skills` | mid | -3pp [-10pp, +0pp] | $+0.0023 [$+0.0000, $+0.0069] | +4382 [+0, +13143] | +1 [+0, +2] | 7% |
| `skills` | strong | +3pp [+0pp, +10pp] | $-0.0024 [$-0.0073, $+0.0000] | -4319 [-12963, +6] | -1 [-2, +0] | 7% |
| `skills` | weak | +0pp [-10pp, +10pp] | $-0.0001 [$-0.0045, $+0.0041] | -26 [-8194, +8114] | -0 [-1, +1] | 7% |
| `spill_to_file` | mid | -3pp [-10pp, +0pp] | $+0.0027 [$+0.0002, $+0.0076] * | +4958 [+522, +13651] * | +1 [+0, +2] | 73% |
| `spill_to_file` | strong | +3pp [+0pp, +10pp] | $-0.0021 [$-0.0070, $+0.0004] | -3735 [-12505, +720] | -1 [-2, +0] | 70% |
| `spill_to_file` | weak | +0pp [+0pp, +0pp] | $+0.0004 [$+0.0003, $+0.0004] * | +792 [+595, +990] * | +0 [+0, +0] | 70% |
| `stale_edit_check` | mid | -3pp [-10pp, +0pp] | $+0.0023 [$+0.0000, $+0.0070] | +4403 [+0, +13187] | +1 [+0, +2] | 7% |
| `stale_edit_check` | strong | +3pp [+0pp, +10pp] | $-0.0024 [$-0.0073, $+0.0000] | -4325 [-12975, +0] | -1 [-2, +0] | 3% |
| `stale_edit_check` | weak | -3pp [-10pp, +0pp] | $+0.0011 [$-0.0007, $+0.0045] | +2310 [-1195, +9200] | +0 [-0, +1] | 10% |
| `subagents` | mid | +0pp [+0pp, +0pp] | $+0.0024 [$+0.0021, $+0.0027] * | +5413 [+4642, +6132] * | +0 [+0, +0] | 100% |
| `subagents` | strong | +0pp [-10pp, +10pp] | $+0.0023 [$-0.0050, $+0.0096] | +5370 [-7808, +18860] | -0 [-2, +2] | 100% |
| `subagents` | weak | -3pp [-10pp, +0pp] | $+0.0040 [$+0.0025, $+0.0078] * | +9007 [+5791, +15992] * | +0 [+0, +1] | 100% |
| `todo_recitation` | mid | +0pp [+0pp, +0pp] | $+0.0026 [$+0.0023, $+0.0029] * | +5964 [+5114, +6764] * | +0 [+0, +0] | 100% |
| `todo_recitation` | strong | +0pp [+0pp, +0pp] | $+0.0025 [$+0.0022, $+0.0028] * | +5515 [+4726, +6273] * | +0 [+0, +0] | 100% |
| `todo_recitation` | weak | -3pp [-13pp, +7pp] | $+0.0051 [$-0.0003, $+0.0114] | +11126 [+1252, +22735] * | +1 [-1, +2] | 100% |
| `tool_examples` | mid | -3pp [-10pp, +0pp] | $+0.0037 [$-0.0003, $+0.0097] | +7514 [-323, +18909] | +0 [-1, +1] | 100% |
| `tool_examples` | strong | +0pp [-10pp, +10pp] | $+0.0016 [$-0.0057, $+0.0089] | +3676 [-10006, +17352] | -0 [-2, +2] | 100% |
| `tool_examples` | weak | +0pp [-10pp, +10pp] | $+0.0013 [$-0.0049, $+0.0085] | +2939 [-11000, +17237] | -0 [-1, +2] | 100% |
| `tool_output_cap` | mid | +0pp [+0pp, +0pp] | $-0.0122 [$-0.0169, $-0.0070] * | -25377 [-36621, -11993] * | +0 [-0, +1] | 73% |
| `tool_output_cap` | strong | +3pp [+0pp, +10pp] | $-0.0130 [$-0.0193, $-0.0075] * | -24696 [-37499, -12632] * | -0 [-2, +1] | 70% |
| `tool_output_cap` | weak | +3pp [+0pp, +10pp] | $-0.0164 [$-0.0216, $-0.0114] * | -35664 [-47682, -24359] * | -0 [-1, +0] | 73% |
| `tool_search` | mid | +0pp [+0pp, +0pp] | $+0.0000 [$-0.0000, $+0.0000] | +4 [-53, +65] | +0 [+0, +0] | 7% |
| `tool_search` | strong | +3pp [+0pp, +10pp] | $-0.0024 [$-0.0073, $+0.0000] | -4325 [-12975, +0] | -1 [-2, +0] | 3% |
| `tool_search` | weak | -7pp [-17pp, +0pp] | $+0.0037 [$+0.0000, $+0.0098] | +7000 [+0, +18295] | +1 [+0, +2] | 7% |
| `verify_before_finish` | mid | +37pp [+20pp, +57pp] * | $+0.0710 [$+0.0385, $+0.1057] * | +138693 [+76498, +204142] * | +12 [+7, +18] * | 43% |
| `verify_before_finish` | strong | +30pp [+13pp, +47pp] * | $+0.0414 [$+0.0165, $+0.0699] * | +78933 [+32426, +130028] * | +7 [+3, +11] * | 33% |
| `verify_before_finish` | weak | +60pp [+40pp, +77pp] * | $+0.1269 [$+0.0886, $+0.1662] * | +262888 [+183466, +342685] * | +22 [+16, +29] * | 73% |
