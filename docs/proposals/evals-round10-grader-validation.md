# Evals round 10: grader validation rates and the grader swap check

Status: built on ws/evals, off by default (tools only; no harness behaviour changes). Needs no interface change
outside evals/ apart from one new field on episode records.

## Why

Round 9 showed a grader can be fooled (bugfix accepted neutered asserts). Two research items say what a grader
audit should report and how to catch the next such change:

- NVIDIA SkillEvaluator grader validation: report false-pass and false-fail rates with Wilson intervals, keep
  abstentions (crashes) as their own outcome, and check repeat stability.
- Red-Teaming the Grader (NeurIPS 2026): swapping only the scorer file flipped 482 fail-to-pass and 412
  pass-to-fail verdicts on the same trajectories; record the scorer version per verdict and report both
  directions. Immutable verdicts bound to verifier version (arXiv 2608.13867) says the same.

## What changed

- `evals/tasks/base.grader_version(task)`: 12-hex hash of every source file in the task class's MRO plus the
  shared helpers. `evals/runner.py` and `evals/run_live.py` now store it on every episode record as
  `grader_version`, so results graded by different code can be told apart before pooling.
- `evals/audit.py`:
  - `--repeats N` grades each probe workspace N times; disagreement comes back as `unstable: a/N accepted`.
  - Every probe carries a digest of what the grader saw (workspace files plus summary and finish flag).
  - `rates()` gives false-pass and false-fail rates with Wilson intervals per family, overall, and overall
    without families whose gold run never passes (planmaze has no oracle support). Crashes, unstable verdicts
    and n/a probes are counted apart.
  - `--json` prints rows with verdicts, digests and grader version.
- `evals/scorer_swap.py --rev <rev>`: extracts an older tree with `git archive`, runs the current audit
  against both trees in subprocesses, compares only probes whose digests match, and lists flips as tightened,
  loosened or crash changes, each called a fix or a regression by the probe's role.

## Results (simulated, all 19 families, 3 seeds, 3 repeats)

| pool | false pass | 95% CI | false fail | 95% CI | crashes | unstable |
|---|---|---|---|---|---|---|
| all families | 0/273 | 0% to 1% | 6/114 | 2% to 11% | 0 | 0 |
| families with an oracle | 0/267 | 0% to 1% | 0/108 | 0% to 3% | 0 | 0 |

The 6 false fails are planmaze's gold and extra-file probes, where the oracle cannot solve the task (known since
round 3), not a grader fault.

Grader swap against round 7's main (e2bc23c) and against the revision that first added the audit (a35084c):
483 verdicts unchanged on identical inputs, 6 tightened and 12 crash changes, all 18 fixes and 0 regressions,
no probe skipped for different inputs. The 18 are exactly round 9's changes (bugfix and bugfix_hard now reject
neutered asserts; four graders fail cleanly instead of crashing on deleted inputs). So the tool finds a real
grader change without being told where it is, and confirms nothing else in grading moved since the audit began.

## What it does not show

- Coverage is thin for some families: catalog, tools_catalog and tools_long_output have only 3 must-fail probes
  that apply (their answers live in the transcript, not files), so their false-pass intervals run to 56%. 183
  of 570 must probes were n/a overall. Family-specific probes would narrow these.
- Gold workspaces come from the oracle; a real model's partial work is not probed.
- Digests compare grader inputs, so a swap across a harness change that alters gold runs skips those probes
  (none did here).

## Proposed use

Run `python -m evals.scorer_swap --rev <last merged main>` before merging any change under evals/tasks/, and
refuse to pool result files whose `grader_version` differs unless the swap shows no flips for those families.

## Tests

tests/test_evals_grader_validation.py (16 tests): version hash, episode field, stability detection, digests,
rates and pools, swap directions and calls, n/a and missing handling, and an end-to-end swap of HEAD against
itself with no flips.
