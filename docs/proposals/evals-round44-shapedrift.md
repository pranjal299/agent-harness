# Evals round 44: shapedrift, what a model does with the result_shape_drift note

Simulated runs only. Lead round 48 merged result_shape_drift (tools round 120) and noted "what a model does with
the note is not measured"; the map showed it moving only cost on mcpfaults. This family measures it end to end.

## The family
`shapedrift` (evals/tasks/shapedrift.py, in EXTRA_FAMILIES): sum the cheapest offers for two products. Between the
two offers_list calls the service changes its result shape: price (dollars) becomes price_cents (rename), or amount
"12.50" (text dollars) becomes 1250 (integer cents, retype). Grader: the right sum in dollars; adding cents to
dollars is counted as a unit error.

Simulated model: for the second product it converts cents to dollars when it reads the harness note (prob.
1 - p_hallucinate) or by itself with prob. 0.3 (rename: the new name says cents) or 0.1 (retype). Assumptions;
ToolBench-X (arXiv 2606.25819) found 48.6% of failures were the model carrying on as if nothing had changed.

## Results (paired by seed and profile, 95% cluster bootstrap)
Data: evals/data/shapedrift_seeds_0-119.md and _1000-1119.md (360 runs a config each).

| setting | success | unit errors | cost |
|---|---|---|---|
| recommended | 61% / 60% | 99 / 95 of 360 | $0.014 |
| -result_shape_drift | 14% / 14% (-47 / -46 pts) | 268 / 260 | -2% |
| minimal | 12% / 15% | 239 / 238 | +14-23% |

By kind: rename 64% vs 22-26% without the note; retype 55-58% vs 2-7%.

## How much rests on the assumption (evals/data/shapedrift_notice_sensitivity.txt, 180 runs a cell)
| self-notice (rename / retype) | preset | without note | gap |
|---|---|---|---|
| 0.3 / 0.1 | 54% | 17% | +37 |
| 0.6 / 0.4 | 68% | 37% | +31 |
| 0.9 / 0.8 | 81% | 70% | +11 |

The note helps at every rate tried; most of the gain is on the retype, where the field name gives no hint.

## Map
shapedrift merged into the sensitivity map: result_shape_drift, completion_checklist and planner_pass move it.
Audit: 0/10 false passes, 0/8 false fails.
