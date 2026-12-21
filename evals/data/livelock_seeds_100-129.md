# Forced compaction livelock, seeds 100-129

forced = recommended without read_window and tool_output_cap, so a whole-file read comes back whole and crosses the compaction trigger; every compaction drops the block (evals/tasks/livelock.py).

| config | success | 95% CI | steps | compactions | cost | used grep | how runs ended |
|---|---|---|---|---|---|---|---|
| recommended | 91% | 83-95% | 43.7 | 0.0 | $0.60 | 10 | done_right 81, step_cap 9 |
| recommended-read_window | 22% | 15-32% | 57.2 | 0.0 | $0.85 | 25 | step_cap 70, done_right 20 |
| recommended-tool_output_cap | 96% | 89-98% | 30.6 | 0.0 | $0.53 | 15 | done_right 86, step_cap 4 |
| forced | 80% | 71-87% | 11.7 | 8.3 | $3.26 | 83 | done_right 72, model_error 17, step_cap 1 |
| forced-loop_detection | 1% | 0-6% | 31.1 | 28.8 | $12.77 | 0 | model_error 74, step_cap 15, done_right 1 |
| forced-compaction_read_ledger | 80% | 71-87% | 11.7 | 8.3 | $3.26 | 83 | done_right 72, model_error 17, step_cap 1 |
| forced+stop_when_stuck | 80% | 71-87% | 11.7 | 8.3 | $3.26 | 83 | done_right 72, model_error 17, step_cap 1 |
| forced-loop_detection+stop_when_stuck | 1% | 0-6% | 30.9 | 28.6 | $12.73 | 0 | model_error 74, step_cap 13, other_error 2, done_right 1 |

- forced vs forced-loop_detection: success +78.9 pts [+68.9, +87.8], cost -9.51 USD a run [-11.87, -7.14]
- forced vs forced-compaction_read_ledger: success +0.0 pts [+0.0, +0.0], cost +0.00 USD a run [+0.00, +0.00]
- forced+stop_when_stuck vs forced: success +0.0 pts [+0.0, +0.0], cost +0.00 USD a run [+0.00, +0.00]
- forced-loop_detection+stop_when_stuck vs forced-loop_detection: success +0.0 pts [+0.0, +0.0], cost -0.05 USD a run [-0.13, +0.00]
- recommended vs forced: success +11.1 pts [+0.0, +22.2], cost -2.67 USD a run [-3.87, -1.75]
