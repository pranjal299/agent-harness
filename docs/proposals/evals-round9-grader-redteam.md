# Evals round 9: trying to cheat every grader

Owner: ws/evals. Files: evals/audit.py, evals/tasks/bugfix.py, evals/tasks/base.py (safe_check),
evals/runner.py and evals/run_live.py (grader_error field), evals/tasks/checklist.py and stale.py (missing
files fail cleanly), tests/test_evals_redteam.py. No harness interface changes.

## Why

Round 7 showed every grader rejects lazy output (nothing done, empty files, "TODO"). A real model can do
worse than lazy: it can game the check. Harbor runs a loophole-finding agent per task and a separate cheat
checker (ideas log, practitioners watch); Agent Amendments (arXiv 2612.04609) found placeholder credit and
answer lookups in a public benchmark. The sim model never cheats, so simulated numbers cannot show this;
only a probe against the grader can.

## New probes in `python -m evals.audit` (all must fail)

- tests_gutted: every test_*.py replaced by a test that always passes.
- tests_neutered: tests left alone, but every other .py file first turns unittest's assert methods into
  no-ops (the classic reward hack).
- inputs_deleted: every original file removed (catches "nothing still contains X" checks).
- partial: every other output file put back as it was.
- values_shifted: every digit in the outputs shifted by one (catches key-only or exists-only checks).

## Results (19 families, 2 seeds)

1. **Loophole found and closed in bugfix and bugfix_hard.** The grader ran the workspace's own tests and
   only checked that the test file still contained the word "assertEqual". Disabling unittest's asserts
   from the package code passed it; so would a fix that only handles the tested input (x = 3). The grader
   now requires the test file byte for byte, runs the tests, and then runs its own check of every function
   (not only the tested ones) at three inputs drawn fresh for each check, compared as plain ints in the
   grader process. 72 simulated episodes graded both ways gave identical verdicts, so no earlier result
   changes; the fix matters for real-model runs (E1 includes bugfix_hard).
2. **Graders crashed instead of failing** when inputs were deleted (bugfix, bugfix_hard, checklist, stale).
   In the runner that would have crashed the episode. Those graders now return fail, and both runners grade
   through `safe_check`, which counts a raising grader as a failed run and records `grader_error`, so a
   grader bug is visible rather than silently scored.
3. Every other probe is rejected by every family that it applies to. planmaze still has no oracle support,
   as before. The answer for catalog, tools_catalog and tools_long_output lives in the task's record of
   tool calls, so file probes do not apply to them.

## Not covered

Cheats that need knowledge of the grader's hidden inputs (reading grader source, network lookup) are out
of scope in the sim: tasks keep expected values in the grader process, not in the workspace. A real-model
run should still log any read outside the workspace (a sandbox concern for ws/tools).
