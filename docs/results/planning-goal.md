# Continuing across sessions: the budget-stop progress note

810 episodes, seeds 0..29, simulated model, 140s. Task `plangoal` (benchreport needing ~28 steps) with 20 steps per session and up to 3 sessions on one workspace. W/L is per seed against `no note` on the same preset. "No context aids" turns off archive_cleared, notes_memory and episode_eviction. Extra bench runs = the one-time benchmark ran more than twice (a session re-ran it).

| arm | profile | success | 95% CI | W/L | p | sessions | baseline ok | tuning ok | extra bench runs | cost $ | $/solved | steps |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| no note | weak | 22/30 | 56%–86% | 0/0 | 1.000 | 2.93 | 73% | 73% | 10% | 0.404 | 0.551 | 53.4 |
| no note | mid | 24/30 | 63%–90% | 0/0 | 1.000 | 2.23 | 80% | 80% | 0% | 0.296 | 0.370 | 40.2 |
| no note | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 2.00 | 100% | 100% | 0% | 0.249 | 0.249 | 32.7 |
| note | weak | 26/30 | 70%–95% | 6/2 | 0.289 | 2.97 | 87% | 87% | 0% | 0.409 | 0.472 | 50.5 |
| note | mid | 30/30 | 89%–100% | 6/0 | 0.031 | 2.00 | 100% | 100% | 0% | 0.270 | 0.270 | 33.8 |
| note | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 2.00 | 100% | 100% | 0% | 0.248 | 0.248 | 31.1 |
| harness part only | weak | 16/30 | 36%–70% | 2/8 | 0.109 | 2.97 | 53% | 53% | 0% | 0.428 | 0.803 | 55.3 |
| harness part only | mid | 27/30 | 74%–97% | 3/0 | 0.250 | 2.23 | 100% | 100% | 0% | 0.283 | 0.314 | 36.6 |
| harness part only | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 2.00 | 100% | 100% | 0% | 0.250 | 0.250 | 32.7 |
| model part only | weak | 26/30 | 70%–95% | 6/2 | 0.289 | 2.97 | 90% | 90% | 3% | 0.394 | 0.454 | 49.1 |
| model part only | mid | 30/30 | 89%–100% | 6/0 | 0.031 | 2.00 | 100% | 100% | 0% | 0.270 | 0.270 | 33.8 |
| model part only | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 2.00 | 100% | 100% | 0% | 0.248 | 0.248 | 31.1 |
| one long session | weak | 6/30 | 10%–37% | 1/17 | 0.000 | 1.00 | 93% | 20% | 0% | 0.415 | 2.073 | 44.8 |
| one long session | mid | 27/30 | 74%–97% | 5/2 | 0.453 | 1.00 | 100% | 90% | 0% | 0.287 | 0.319 | 33.8 |
| one long session | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 1.00 | 100% | 100% | 0% | 0.255 | 0.255 | 31.2 |
| no note, no context aids | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 100% | 0.480 | n/a | 60.0 |
| no note, no context aids | mid | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 100% | 0.532 | n/a | 60.0 |
| no note, no context aids | strong | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 100% | 0.561 | n/a | 60.0 |
| note, no context aids | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 0% | 0.557 | n/a | 60.0 |
| note, no context aids | mid | 23/30 | 59%–88% | 23/0 | 0.000 | 2.67 | 87% | 77% | 0% | 0.449 | 0.586 | 47.4 |
| note, no context aids | strong | 29/30 | 83%–99% | 29/0 | 0.000 | 2.00 | 97% | 100% | 3% | 0.280 | 0.289 | 30.3 |
| harness part only, no context aids | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 0% | 0.514 | n/a | 60.0 |
| harness part only, no context aids | mid | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 0% | 0.551 | n/a | 60.0 |
| harness part only, no context aids | strong | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 0% | 0.572 | n/a | 60.0 |
| model part only, no context aids | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 0% | 0.555 | n/a | 60.0 |
| model part only, no context aids | mid | 16/30 | 36%–70% | 16/0 | 0.000 | 2.67 | 67% | 73% | 17% | 0.435 | 0.816 | 46.3 |
| model part only, no context aids | strong | 29/30 | 83%–99% | 29/0 | 0.000 | 2.00 | 97% | 100% | 3% | 0.279 | 0.289 | 30.3 |
