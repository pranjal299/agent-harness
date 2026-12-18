# Continuing across sessions: the budget-stop progress note

810 episodes, seeds 100..129, simulated model, 141s. Task `plangoal` (benchreport needing ~28 steps) with 20 steps per session and up to 3 sessions on one workspace. W/L is per seed against `no note` on the same preset. "No context aids" turns off archive_cleared, notes_memory and episode_eviction. Extra bench runs = the one-time benchmark ran more than twice (a session re-ran it).

| arm | profile | success | 95% CI | W/L | p | sessions | baseline ok | tuning ok | extra bench runs | cost $ | $/solved | steps |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| no note | weak | 20/30 | 49%–81% | 0/0 | 1.000 | 2.97 | 67% | 77% | 17% | 0.394 | 0.592 | 53.2 |
| no note | mid | 26/30 | 70%–95% | 0/0 | 1.000 | 2.13 | 87% | 90% | 3% | 0.282 | 0.325 | 37.9 |
| no note | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 2.00 | 100% | 100% | 0% | 0.247 | 0.247 | 32.7 |
| note | weak | 23/30 | 59%–88% | 5/2 | 0.453 | 3.00 | 83% | 80% | 0% | 0.405 | 0.529 | 50.5 |
| note | mid | 30/30 | 89%–100% | 4/0 | 0.125 | 2.03 | 100% | 100% | 0% | 0.264 | 0.264 | 33.4 |
| note | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 2.00 | 100% | 100% | 0% | 0.247 | 0.247 | 31.1 |
| harness part only | weak | 18/30 | 42%–75% | 4/6 | 0.754 | 3.00 | 67% | 60% | 0% | 0.416 | 0.694 | 54.6 |
| harness part only | mid | 30/30 | 89%–100% | 4/0 | 0.125 | 2.13 | 100% | 100% | 0% | 0.276 | 0.276 | 36.2 |
| harness part only | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 2.00 | 100% | 100% | 0% | 0.249 | 0.249 | 32.7 |
| model part only | weak | 25/30 | 66%–93% | 6/1 | 0.125 | 2.97 | 83% | 87% | 7% | 0.395 | 0.474 | 49.8 |
| model part only | mid | 29/30 | 83%–99% | 3/0 | 0.250 | 2.03 | 97% | 100% | 0% | 0.264 | 0.273 | 33.3 |
| model part only | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 2.00 | 100% | 100% | 0% | 0.247 | 0.247 | 31.1 |
| one long session | weak | 2/30 | 2%–21% | 1/19 | 0.000 | 1.00 | 90% | 7% | 0% | 0.414 | 6.206 | 45.4 |
| one long session | mid | 23/30 | 59%–88% | 2/5 | 0.453 | 1.00 | 100% | 77% | 0% | 0.290 | 0.379 | 34.8 |
| one long session | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 1.00 | 100% | 100% | 0% | 0.256 | 0.256 | 31.5 |
| no note, no context aids | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 100% | 0.484 | n/a | 60.0 |
| no note, no context aids | mid | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 100% | 0.534 | n/a | 60.0 |
| no note, no context aids | strong | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 100% | 0.560 | n/a | 60.0 |
| note, no context aids | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 0% | 0.565 | n/a | 60.0 |
| note, no context aids | mid | 16/30 | 36%–70% | 16/0 | 0.000 | 2.63 | 80% | 57% | 7% | 0.447 | 0.839 | 46.8 |
| note, no context aids | strong | 30/30 | 89%–100% | 30/0 | 0.000 | 2.07 | 100% | 100% | 0% | 0.293 | 0.293 | 31.3 |
| harness part only, no context aids | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 0% | 0.521 | n/a | 60.0 |
| harness part only, no context aids | mid | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 0% | 0.554 | n/a | 60.0 |
| harness part only, no context aids | strong | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 0% | 0.574 | n/a | 60.0 |
| model part only, no context aids | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 3.00 | 0% | 0% | 0% | 0.563 | n/a | 60.0 |
| model part only, no context aids | mid | 11/30 | 22%–54% | 11/0 | 0.001 | 2.57 | 60% | 60% | 20% | 0.431 | 1.174 | 45.5 |
| model part only, no context aids | strong | 25/30 | 66%–93% | 25/0 | 0.000 | 2.07 | 83% | 100% | 17% | 0.293 | 0.351 | 31.4 |
