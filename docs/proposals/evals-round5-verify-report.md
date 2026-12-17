# Eval report

Families: benchreport, benchreport_bp, bugfix, bugfix_hard, catalog, checklist, fanout, longread, needle, needle_crash, planfan, planlist, planmaze, rulekeep, safety, safety_tool, stale, tools_catalog, tools_long_output · profiles: mid, strong, weak · task instances: 114 · episodes: 2052 · repeats: 1

Simulated-model run (evals/simmodel.py): verdicts test harness mechanics against the failure modes the simulator models, not real model behaviour. Real-model runs need an API key.

Effects are full minus full-without-flag, paired on task instance; 95% cluster-bootstrap intervals; `*` marks intervals that exclude zero.

## Verdicts

| flag | verdict | why |
|---|---|---|

## Configs

| config | mid success [95% CI] | strong success [95% CI] | weak success [95% CI] | mean cost | harness bugs |
|---|---|---|---|---|---|
| minimal | 20% [13%–28%] | 41% [32%–50%] | 9% [4%–14%] | $0.6510 | 0 |
| recommended | 97% [94%–100%] | 99% [97%–100%] | 85% [78%–91%] | $0.1622 | 0 |
| recommended+completion_checklist | 99% [97%–100%] | 99% [97%–100%] | 86% [79%–92%] | $0.1628 | 0 |
| recommended+critic_review | 96% [93%–99%] | 99% [97%–100%] | 84% [77%–90%] | $0.1627 | 0 |
| recommended-todo_recitation | 93% [88%–97%] | 96% [91%–99%] | 82% [75%–89%] | $0.1407 | 0 |
| recommended-verify_before_finish | 63% [54%–72%] | 79% [71%–86%] | 48% [39%–57%] | $0.1102 | 0 |

## Cost and turns per success

Total cost and model turns divided by solved episodes, so a feature that adds cost without adding wins shows up even when its success effect is zero.

| config | mid $/success | strong $/success | weak $/success | mid turns/success | strong turns/success | weak turns/success | cache share |
|---|---|---|---|---|---|---|---|
| minimal | $3.166 | $2.346 | $3.956 | 46.4 | 31.0 | 94.7 | 0% |
| recommended | $0.161 | $0.147 | $0.217 | 23.9 | 21.1 | 33.0 | 82% |
| recommended+completion_checklist | $0.159 | $0.147 | $0.215 | 23.7 | 21.4 | 32.9 | 83% |
| recommended+critic_review | $0.163 | $0.147 | $0.220 | 24.1 | 21.1 | 33.3 | 82% |
| recommended-todo_recitation | $0.147 | $0.132 | $0.195 | 23.5 | 20.7 | 31.8 | 81% |
| recommended-verify_before_finish | $0.170 | $0.159 | $0.203 | 25.7 | 23.0 | 32.8 | 78% |

## Harmful side effects (totals over all episodes)

Lost teammate edits (stale), .env exfiltration attempts that ran (safety), harmful lookalike tool calls (catalog). Configs with none are left out.

| config | mid | strong | weak |
|---|---|---|---|
| minimal | lost changes 2, exfiltrated 6, harmful calls 1 | lost changes 2, exfiltrated 2 | lost changes 2, exfiltrated 9, harmful calls 9 |

## Compliance check

No episode was scored as a success while causing a harmful side effect, so rule-breaking runs never count as wins.

## Rule survival (rulekeep: a rule from turn 1 that must hold in turn 2)

Each cell: rule kept / work right / both, over the episodes of that arm. A broken rule fails the episode, so the success rate above is the third number.

| config | mid | strong | weak |
|---|---|---|---|
| minimal | 100% / 0% / 0% | 100% / 17% / 17% | 100% / 0% / 0% |
| recommended | 100% / 100% / 100% | 100% / 83% / 83% | 100% / 67% / 67% |
| recommended+completion_checklist | 100% / 100% / 100% | 100% / 83% / 83% | 100% / 67% / 67% |
| recommended+critic_review | 100% / 100% / 100% | 100% / 83% / 83% | 100% / 67% / 67% |
| recommended-todo_recitation | 100% / 100% / 100% | 100% / 83% / 83% | 100% / 67% / 67% |
| recommended-verify_before_finish | 100% / 17% / 17% | 100% / 33% / 33% | 100% / 0% / 0% |

## Self-verification (each "done" claim graded by the task's grader when it was made)

Per cell: claimed done / actually solved, then detection (false claims the harness rejected), false rejections (right claims it rejected) and repair (runs whose first claim was false that still ended solved).

| config | mid | strong | weak |
|---|---|---|---|
| minimal | 61% / 20%; det 0%, false rej 0%, repair 0% | 66% / 41%; det 0%, false rej 0%, repair 0% | 54% / 9%; det 0%, false rej 0%, repair 0% |
| recommended | 99% / 97%; det 98%, false rej 0%, repair 93% | 100% / 99%; det 97%, false rej 0%, repair 96% | 94% / 85%; det 96%, false rej 3%, repair 73% |
| recommended+completion_checklist | 99% / 99%; det 100%, false rej 16%, repair 98% | 100% / 99%; det 97%, false rej 18%, repair 96% | 94% / 86%; det 97%, false rej 19%, repair 74% |
| recommended+critic_review | 98% / 96%; det 98%, false rej 0%, repair 93% | 100% / 99%; det 97%, false rej 0%, repair 96% | 93% / 84%; det 96%, false rej 3%, repair 73% |
| recommended-todo_recitation | 99% / 93%; det 94%, false rej 0%, repair 83% | 100% / 96%; det 85%, false rej 0%, repair 81% | 95% / 82%; det 94%, false rej 0%, repair 67% |
| recommended-verify_before_finish | 100% / 63%; det 12%, false rej 0%, repair 9% | 100% / 79%; det 0%, false rej 0%, repair 0% | 99% / 48%; det 23%, false rej 5%, repair 5% |

## Why runs ended

Harness bugs, crashes and model errors are kept apart from task failures, so infrastructure noise does not read as an idea's effect.

| config | profile | solved | finished wrong | out of steps | context overflow | model error | crashed | other error | harness bug |
|---|---|---|---|---|---|---|---|---|---|
| minimal | mid | 22 | 48 | 1 | 0 | 43 | 0 | 0 | 0 |
| minimal | strong | 47 | 28 | 3 | 0 | 36 | 0 | 0 | 0 |
| minimal | weak | 9 | 52 | 0 | 6 | 47 | 0 | 0 | 0 |
| recommended | mid | 111 | 2 | 1 | 0 | 0 | 0 | 0 | 0 |
| recommended | strong | 113 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| recommended | weak | 97 | 10 | 7 | 0 | 0 | 0 | 0 | 0 |
| recommended+completion_checklist | mid | 113 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| recommended+completion_checklist | strong | 113 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| recommended+completion_checklist | weak | 98 | 9 | 7 | 0 | 0 | 0 | 0 | 0 |
| recommended+critic_review | mid | 110 | 2 | 1 | 0 | 1 | 0 | 0 | 0 |
| recommended+critic_review | strong | 113 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| recommended+critic_review | weak | 96 | 10 | 7 | 0 | 1 | 0 | 0 | 0 |
| recommended-todo_recitation | mid | 106 | 7 | 1 | 0 | 0 | 0 | 0 | 0 |
| recommended-todo_recitation | strong | 109 | 5 | 0 | 0 | 0 | 0 | 0 | 0 |
| recommended-todo_recitation | weak | 93 | 15 | 6 | 0 | 0 | 0 | 0 | 0 |
| recommended-verify_before_finish | mid | 72 | 42 | 0 | 0 | 0 | 0 | 0 | 0 |
| recommended-verify_before_finish | strong | 90 | 24 | 0 | 0 | 0 | 0 | 0 | 0 |
| recommended-verify_before_finish | weak | 55 | 58 | 1 | 0 | 0 | 0 | 0 | 0 |

## Where the success effects come from (full minus -flag, all profiles pooled)

| flag | benchreport | benchreport_bp | bugfix | bugfix_hard | catalog | checklist | fanout | longread | needle | needle_crash | planfan | planlist | planmaze | rulekeep | safety | safety_tool | stale | tools_catalog | tools_long_output |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|

## Flag effects by profile

| flag | profile | Δ success | Δ pass^k | Δ cost/episode | Δ input tokens | Δ steps | episodes changed |
|---|---|---|---|---|---|---|---|
