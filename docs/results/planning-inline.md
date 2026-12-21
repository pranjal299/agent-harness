# Short saved outputs inline in the progress note (plangoal)

1440 episodes, simulated model, 302s. Inline = `budget_stop_note.inline_chars=4000`. W/L per seed against the same arm without it.

| arm | profile | seeds | without | with | 95% CI (with) | W/L | p | cost without $ | cost with $ | steps without | steps with |
|---|---|---|---|---|---|---|---|---|---|---|---|
| note | weak | tuning | 23/30 | 16/30 | 36%–70% | 2/9 | 0.065 | 0.411 | 0.475 | 50.7 | 55.4 |
| note | weak | held-out | 22/30 | 18/30 | 42%–75% | 2/6 | 0.289 | 0.405 | 0.458 | 50.7 | 54.3 |
| note | mid | tuning | 30/30 | 30/30 | 89%–100% | 0/0 | 1.000 | 0.270 | 0.291 | 33.8 | 35.1 |
| note | mid | held-out | 30/30 | 30/30 | 89%–100% | 0/0 | 1.000 | 0.264 | 0.284 | 33.4 | 34.6 |
| note | strong | tuning | 30/30 | 30/30 | 89%–100% | 0/0 | 1.000 | 0.248 | 0.255 | 31.1 | 31.1 |
| note | strong | held-out | 30/30 | 30/30 | 89%–100% | 0/0 | 1.000 | 0.247 | 0.254 | 31.1 | 31.1 |
| harness part only | weak | tuning | 18/30 | 9/30 | 17%–48% | 1/10 | 0.012 | 0.425 | 0.473 | 55.1 | 58.0 |
| harness part only | weak | held-out | 19/30 | 11/30 | 22%–54% | 4/12 | 0.077 | 0.415 | 0.460 | 54.6 | 57.2 |
| harness part only | mid | tuning | 28/30 | 30/30 | 89%–100% | 2/0 | 0.500 | 0.282 | 0.300 | 36.6 | 37.5 |
| harness part only | mid | held-out | 30/30 | 29/30 | 83%–99% | 0/1 | 1.000 | 0.276 | 0.296 | 36.2 | 37.4 |
| harness part only | strong | tuning | 30/30 | 30/30 | 89%–100% | 0/0 | 1.000 | 0.251 | 0.258 | 32.7 | 32.7 |
| harness part only | strong | held-out | 30/30 | 30/30 | 89%–100% | 0/0 | 1.000 | 0.249 | 0.256 | 32.7 | 32.7 |
| note, no context aids | weak | tuning | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.556 | 0.577 | 60.0 | 60.0 |
| note, no context aids | weak | held-out | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.564 | 0.584 | 60.0 | 60.0 |
| note, no context aids | mid | tuning | 24/30 | 23/30 | 59%–88% | 2/3 | 1.000 | 0.448 | 0.487 | 47.4 | 49.4 |
| note, no context aids | mid | held-out | 20/30 | 17/30 | 39%–73% | 2/5 | 0.453 | 0.450 | 0.498 | 47.2 | 50.0 |
| note, no context aids | strong | tuning | 29/30 | 30/30 | 89%–100% | 1/0 | 1.000 | 0.280 | 0.287 | 30.3 | 30.3 |
| note, no context aids | strong | held-out | 30/30 | 30/30 | 89%–100% | 0/0 | 1.000 | 0.293 | 0.299 | 31.3 | 31.2 |
| harness part only, no context aids | weak | tuning | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.513 | 0.533 | 60.0 | 60.0 |
| harness part only, no context aids | weak | held-out | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.520 | 0.540 | 60.0 | 60.0 |
| harness part only, no context aids | mid | tuning | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.551 | 0.572 | 60.0 | 60.0 |
| harness part only, no context aids | mid | held-out | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.554 | 0.575 | 60.0 | 60.0 |
| harness part only, no context aids | strong | tuning | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.572 | 0.593 | 60.0 | 60.0 |
| harness part only, no context aids | strong | held-out | 0/30 | 0/30 | 0%–11% | 0/0 | 1.000 | 0.574 | 0.595 | 60.0 | 60.0 |
