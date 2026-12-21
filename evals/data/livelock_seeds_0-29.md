# Forced compaction livelock, seeds 0-29

forced = recommended without read_window and tool_output_cap, so a whole-file read comes back whole and crosses the compaction trigger; every compaction drops the block (evals/tasks/livelock.py).

| config | success | 95% CI | steps | compactions | cost | used grep | how runs ended |
|---|---|---|---|---|---|---|---|
| recommended | 88% | 79-93% | 45.8 | 0.0 | $0.62 | 14 | done_right 76, step_cap 14 |
| recommended-read_window | 24% | 17-34% | 56.5 | 0.0 | $0.82 | 26 | step_cap 69, done_right 21 |
| recommended-tool_output_cap | 96% | 89-98% | 32.0 | 0.0 | $0.54 | 17 | done_right 86, step_cap 4 |
| forced | 73% | 63-81% | 10.4 | 6.8 | $2.54 | 78 | done_right 66, model_error 24 |
| forced-loop_detection | 1% | 0-6% | 25.0 | 23.1 | $10.67 | 0 | model_error 79, step_cap 10, done_right 1 |
| forced-compaction_read_ledger | 73% | 63-81% | 10.4 | 6.8 | $2.54 | 78 | done_right 66, model_error 24 |
| forced+stop_when_stuck | 73% | 63-81% | 10.4 | 6.8 | $2.54 | 78 | done_right 66, model_error 24 |
| forced-loop_detection+stop_when_stuck | 1% | 0-6% | 24.9 | 23.1 | $10.66 | 0 | model_error 79, step_cap 9, other_error 1, done_right 1 |

- forced vs forced-loop_detection: success +72.2 pts [+57.8, +85.6], cost -8.12 USD a run [-9.92, -6.21]
- forced vs forced-compaction_read_ledger: success +0.0 pts [+0.0, +0.0], cost +0.00 USD a run [+0.00, +0.00]
- forced+stop_when_stuck vs forced: success +0.0 pts [+0.0, +0.0], cost +0.00 USD a run [+0.00, +0.00]
- forced-loop_detection+stop_when_stuck vs forced-loop_detection: success +0.0 pts [+0.0, +0.0], cost -0.01 USD a run [-0.02, +0.00]
- recommended vs forced: success +14.4 pts [-1.1, +32.2], cost -1.93 USD a run [-2.71, -1.31]
