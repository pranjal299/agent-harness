# Evals round 43: emptyfilter, an end-to-end task for empty_result_value_hints

Simulated runs only. The lead merged empty_result_value_hints (tools round 119, default on) on its own bench; the map
showed it blind on every suite family. This family gives the gate a family that moves when it changes.

## The family
`emptyfilter` (evals/tasks/emptyfilter.py, in EXTRA_FAMILIES): count orders with a status or priority in one region
and submit the number. The user's wording differs from the service's spelling ("canceled"/"cancelled",
"Shipped"/"shipped", "high-priority"/"high", "on hold"/"on_hold"). orders_recent shows the latest orders (so the
harness has seen the spellings); orders_search matches exactly and returns an empty list on a miss. Grader: the right
count, submitted once; 0 is always wrong.

Simulated model: after an empty search it submits 0 unless it repairs the value. It repairs when it reads a note that
names the spelling or lists the values seen (prob. 1 - p_hallucinate), or by itself with prob. NOTICE = 0.15, an
assumption (SilentProbe, arXiv 2609.00035, saw agent loops repair none). A note never lowers the repair rate.

## Results (paired by seed and profile, 95% cluster bootstrap)
Data: evals/data/emptyfilter_seeds_0-119.md and _1000-1119.md (360 runs a config each).

| setting | success | wrong "0" answers | cost a run |
|---|---|---|---|
| recommended | 65% / 61% | 96 / 83 of 360 | $0.016 |
| -empty_result_value_hints | 10% / 9% (-55 / -52 pts) | 299 / 277 | -9% |
| -schema_from_prose | same as preset | | |
| minimal | 9% / 7% | 257 / 249 | +25% |

## How much rests on the assumption (evals/data/emptyfilter_notice_sensitivity.txt, 180 runs a cell)
| self-repair rate without a note | preset | without hints | gap |
|---|---|---|---|
| 0.15 | 71% | 11% | +60 |
| 0.50 | 82% | 51% | +31 |
| 0.85 | 90% | 81% | +9 |

The hints help at every rate tried; the size of the gain is mostly how often a model would catch the spelling itself.
A first version let a note lower the repair rate (no-hints beat hints at 0.85); fixed before these runs.

## Map
emptyfilter merged into the sensitivity map: empty_result_value_hints and completion_checklist move it; the hints flag
stays blind on every other family. Audit: 0/10 false passes, 0/8 false fails.
