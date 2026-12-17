# Stale .pyc after an edit: an eval bug and a harness bug

Status: fixed on main in 0a03919 (edits delete cached bytecode, the verifier runs python -B,
SimModel hides paths and timings). Kept as the record of the evidence. Point 3 (bugfix is now
saturated) is still open.

From the tools workstream (ws/tools). This needs a change in core (the edit tools) and in
evals/runner.py, so it is the lead's and the evals workstream's call.

## What happens

Python trusts a cached `__pycache__/*.pyc` when the source file's mtime (whole seconds) and size
match what the cache recorded. When the agent runs the tests, then edits a file in the same
second, and the edit leaves the size unchanged (a one-character fix such as `+` to `-`, `0` to `1`, or `>` to `<`), the next test run imports the
old bytecode. The fix is on disk, but the tests still fail. Whether this happens depends on
wall-clock timing, so it is random from run to run.

## Evidence (bugfix family, 30 seeds per profile, simulated models)

The same config run three times in one process: seeds 1 and 3 passed once and then failed twice
(31 steps, stuck re-running failing tests); seed 4 changed input tokens between runs. With
`PYTHONDONTWRITEBYTECODE=1` all three runs of every seed are identical.

| setting | weak | mid | strong | A/A (same config twice), paired wins/losses on weak |
|---|---|---|---|---|
| bytecode on (current) | 17-22/30 | 24-26/30 | 25-27/30 | 2 / 7 |
| `PYTHONDONTWRITEBYTECODE=1` | 30/30 | 30/30 | 30/30 | 0 / 0 |

So most bugfix failures in the current numbers come from stale bytecode, not from the model or
the harness features being compared, and paired comparisons on bugfix had a noise floor of
several episodes per 30. Earlier bugfix conclusions from any workstream should be re-run.
With the fix bugfix is saturated (30/30 everywhere), so it no longer separates configs.

## Proposed changes

1. Harness (edit_file / write_file, any tool that writes a `.py`): after writing, remove that
   file's entries in the sibling `__pycache__` (`<stem>.*.pyc`), or bump the mtime past the
   cached one. This is a real-world bug, not only an eval artifact: an agent can "fix" code
   and watch the tests still fail. It belongs behind a switch, for example `invalidate_bytecode`
   (default on), so an eval can show the effect.
2. Evals: set `PYTHONDONTWRITEBYTECODE=1` in the runner (or rely on 1) so results are
   repeatable, and add an A/A row (same config under two names) to every ablation report.
3. bugfix needs harder seeds now that it is saturated: more bugs per seed, or bugs whose tests
   need two edits.

`harness/tools/bench/ablate.py` on ws/tools already sets the variable for its own runs.
