# ws/evals round 24: heldvalue joins the suite; a forced compaction-livelock arm

## 1. heldvalue in the suite (lead's ask, round 25)

- Registered in `FAMILIES` (evals/suite.py). Audit on 4 seeds: 0/28 false passes, 0/12 false fails.
- The oracle profile now always rereads state/release.json before answering. Before, it rechecked only when told
  or with P_RECHECK, so the gold solver failed under "full" (which predates held_value_check) and "minimal".
  Scripted profiles are unchanged, so the lead's seeds 800-839 result stands.
- Settings map: `python -m evals.sensitivity --families heldvalue --seeds 2 --save --merge` added its rows (seeds
  0-1 on main 99fe390) to the map, which now lists 24 families. `--merge` is new: it keeps the other families' rows
  as built and records the addition under `meta.merged`. The other 23 families' rows date from main 239eb79,
  before rule_guard, cached_compaction and held_value_check went on. A full rebuild is due when the lead wants one.
- The gate now adds heldvalue when held_value_check changes. No flag's heldvalue row shows success rising when the
  flag is off.

## 2. Forced compaction livelock (intake 25: ws/context with ws/evals)

Idea: arXiv 2612.29384. A summary drops a file the agent needs; rereading it triggers another compaction; the run
burns its budget with no new information.

`evals/tasks/livelock.py`: spec/limits.md is sized to 80% of the run's context window (the runner now calls
`task.set_window(window)` before setup when a task has it), so one whole-file read crosses the 75% trigger. The
answer needs a 30-line block from it, and the sim's summary keeps none of it. The family is in `EXTRA_FAMILIES`,
runnable by name but outside the gate and the settings map, because it forces a failure on purpose.
`python -m evals.tasks.livelock --seeds 0-29 --save <path>` runs the eight configs below.

Results (simulated; 3 profiles; 90 runs a cell; seeds 0-29 / 100-129). "forced" is recommended without read_window
and tool_output_cap, so the whole-file read comes back whole.

| config | success | compactions a run | cost a run |
|---|---|---|---|
| forced | 73% / 80% | 6.8 / 8.3 | $2.54 / $3.26 |
| forced without loop_detection | 1% / 1% | 23 / 29 | $10.67 / $12.77 |
| forced without compaction_read_ledger | same as forced | | |
| forced with stop_when_stuck | same as forced | | |
| recommended | 88% / 91% | 0 | $0.62 / $0.60 |
| recommended without read_window | 24% / 22% | 0 | $0.82 / $0.85 |
| recommended without tool_output_cap | 96% / 96% | 0 | $0.54 / $0.53 |

- **loop_detection is what breaks the loop**: +72 / +79 points, $8.12 / $9.51 cheaper a run. Without it the runs
  reread and compact until a simulated model error or the step cap ends them (median 22 steps).
- **stop_when_stuck never fired in a loop** (3 stops in 1,440 runs, none in a loop that a stop would have
  saved). It needs 8 idle turns and 40% of the step budget (24 of 60 steps); the loop runs ended before step 24.
  Its hashes already outlive a compaction, so a reread does count as no progress; the patience and the step floor
  are what keep it from acting.
- **compaction_read_ledger has no effect here.** As modelled, the agent ignores the list of files it has read.
  A real model might skip the reread and guess, which would be worse; a live run would show which.
- **In the preset the livelock cannot form**: read_window pages the file, so no single read crosses the trigger.
  Without read_window, the capped read hides line numbers, and success drops to 22-24% (runs hit the step cap).
- Removing tool_output_cap scored better than the preset here (96% vs 88-91%). That rests on how the modelled agent
  pages after a capped read (60-line pages instead of the 100-line window), so read it as a pointer to check
  live, not as a case to drop the cap.

## Proposals

- ws/planning (stop_when_stuck): let a short run of compactions that each bring back only content already seen
  (for example 3 in a row) stop the run without the 40% step floor, since each such cycle is the costliest kind of
  idle turn. The arm's "forced without loop_detection" cell is the test case.
- Lead: keep loop_detection on; it is the only mechanism here that ends the livelock.
