# placeholder_check on the top-level run

1440 episodes, simulated model, 340s. Check = `placeholder_check` with `scope=all`. W/L is per seed against the same arm without the check. Tuning seeds 0..29, held-out seeds 100..129.

| task | profile | seeds | without | with | 95% CI (with) | W/L | p | cost without $ | cost with $ |
|---|---|---|---|---|---|---|---|---|---|
| planreport, lead reads itself | weak | tuning | 26/30 | 28/30 | 79%–98% | 2/0 | 0.500 | 0.338 | 0.339 |
| planreport, lead reads itself | weak | held-out | 19/30 | 23/30 | 59%–88% | 4/0 | 0.125 | 0.337 | 0.340 |
| planreport, lead reads itself | mid | tuning | 30/30 | 30/30 | 89%–100% | 0/0 | 1.000 | 0.281 | 0.281 |
| planreport, lead reads itself | mid | held-out | 29/30 | 29/30 | 83%–99% | 0/0 | 1.000 | 0.277 | 0.277 |
| planreport, lead reads itself | strong | tuning | 29/30 | 29/30 | 83%–99% | 0/0 | 1.000 | 0.256 | 0.256 |
| planreport, lead reads itself | strong | held-out | 30/30 | 30/30 | 89%–100% | 0/0 | 1.000 | 0.255 | 0.255 |
| planreport, lead reads itself, no context aids | weak | tuning | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.587 | 0.597 |
| planreport, lead reads itself, no context aids | weak | held-out | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.584 | 0.599 |
| planreport, lead reads itself, no context aids | mid | tuning | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.592 | 0.634 |
| planreport, lead reads itself, no context aids | mid | held-out | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.584 | 0.627 |
| planreport, lead reads itself, no context aids | strong | tuning | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.592 | 0.675 |
| planreport, lead reads itself, no context aids | strong | held-out | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.591 | 0.672 |
| plangoal, progress note | weak | tuning | 23/30 | 23/30 | 59%–88% | 0/0 | 1.000 | 0.411 | 0.411 |
| plangoal, progress note | weak | held-out | 22/30 | 22/30 | 56%–86% | 0/0 | 1.000 | 0.405 | 0.405 |
| plangoal, progress note | mid | tuning | 30/30 | 30/30 | 89%–100% | 0/0 | 1.000 | 0.270 | 0.270 |
| plangoal, progress note | mid | held-out | 30/30 | 30/30 | 89%–100% | 0/0 | 1.000 | 0.264 | 0.264 |
| plangoal, progress note | strong | tuning | 30/30 | 30/30 | 89%–100% | 0/0 | 1.000 | 0.248 | 0.248 |
| plangoal, progress note | strong | held-out | 30/30 | 30/30 | 89%–100% | 0/0 | 1.000 | 0.247 | 0.247 |
| plangoal, progress note, no context aids | weak | tuning | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.556 | 0.556 |
| plangoal, progress note, no context aids | weak | held-out | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.564 | 0.564 |
| plangoal, progress note, no context aids | mid | tuning | 23/30 | 24/30 | 63%–90% | 1/0 | 1.000 | 0.447 | 0.448 |
| plangoal, progress note, no context aids | mid | held-out | 15/30 | 20/30 | 49%–81% | 5/0 | 0.062 | 0.445 | 0.450 |
| plangoal, progress note, no context aids | strong | tuning | 29/30 | 29/30 | 83%–99% | 0/0 | 1.000 | 0.280 | 0.280 |
| plangoal, progress note, no context aids | strong | held-out | 30/30 | 30/30 | 89%–100% | 0/0 | 1.000 | 0.293 | 0.293 |
