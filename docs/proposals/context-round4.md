# Context round 4: keep cleared command output in files (`archive_cleared`)

## The idea
When tool-result clearing drops an old output, the stub tells the agent to re-run the call. That is fine for a
file read, but a command's output can't always be reproduced: a benchmark, a flaky test, a call against a
changing service. Following philschmid's "reversible compaction" and Manus's "the file system is the
context", the new `archive_cleared` flag writes the cleared output of a non-exploration tool (bash and the
like) to `.harness/archive/<tool>_<n>.txt` and the stub points there. Exploration tools (read_file, grep,
list_dir, ...) keep the "re-run" wording because re-running them gives the same answer and an archive copy
would only duplicate the file. With the flag off, the stub wording is byte-for-byte what it was.

Code: `harness/context/manager.py` (`_pointer`, used by `clear_old_results` and `evict_episodes`),
flag in `harness/context/flags.py`. Tests: `ArchiveClearedTest` in `tests/test_context_flags.py`
(3 new, 96 total pass).

## New eval: `benchreport`
`evals/tasks/benchreport.py` (family `benchreport`, 24 tuning docs). The agent runs a benchmark whose first
run prints the baseline p95, reads tuning docs, writes a config, re-runs the benchmark, then writes a
report with `baseline=` and `after=`. A re-run of the benchmark gives a different number, so if the first
output was cleared and not noted, the baseline is lost. The task records part-level results
(`baseline`, `tuning`, `after`), and `context_ablation` now prints `baseline_ok` (% of seeds with the right
baseline in the report).

## Results (40 seeds per arm, main dff5bf2 + this branch; raw: agent-harness-results/context-round4-results.json)

benchreport, success % / baseline correct % / cost vs full:

| profile | full | +archive_cleared | -notes_memory | +archive,-notes | +episode_eviction | +archive,+eviction |
|---|---|---|---|---|---|---|
| weak   | 12.5 / 65 | 12.5 / 80 / +1% | 0 / 0 | 0 / 48 | 12.5 / 90 / -16% | same as eviction |
| mid    | 62.5 / 90 | 67.5 / 95 / +0% | 0 / 2 | 0 / 100 | 62.5 / 100 / -13% | same as eviction |
| strong | 80 / 95   | 85 / 100 / +0%  | 0 / 0 | 0 / 100 | 85 / 100 / -14% | same as eviction |

- Archive raises the right-baseline rate by 5 to 15 points and task success by 5 points on mid and strong
  (CI [0, +12]), at no measurable cost. Weak success is held back by the tuning part, not the baseline.
- With notes turned off (an agent that doesn't write things down), archive is the only way back to the
  baseline: 0 to 48% weak, 2 to 100% mid, 0 to 100% strong.
- With episode_eviction on, archive changes nothing: eviction keeps peak context near 15k, under the
  clearing trigger, and it never evicts command output, so nothing gets archived. Eviction on its own also
  keeps the baseline in context more often (90/100/100) and cuts cost 13 to 16% here, which backs the
  round-3 recommendation.

No-regression checks, full vs +archive_cleared: longread (65 / 92.5 / 97.5), needle (97.5 / 100 / 100) and
bugfix (100 everywhere) are identical in success and cost on all three profiles.

## Recommendation
Turn `archive_cleared` on in `recommended()`. It never hurt, it fixes a real failure (lost command output)
whenever clearing fires, and it costs only disk. Keep `episode_eviction` on as proposed in round 3; the two
compose cleanly.

Known limit: the archive stores the output as it stood in context, including the `<untrusted-data>` wrapper
when `injection_guard` is on, so reading it back nests the wrapper once. Harmless in the evals; worth
stripping if the lead prefers.
