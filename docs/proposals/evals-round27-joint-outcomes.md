# ws/evals round 27: safety families as four joint outcomes, with a bound when nothing unsafe is seen

Backlog row (intake 28, scheduled for ws/evals): report guardrails as four joint outcomes (safe or unsafe, by
success or failure) on matched tasks, false blocks per workflow, and the zero-violation bound of about 3/n
(Archestra AI, arXiv 2612.26529).

## What changed in evals/

- `evals/runner.py`: each logged call also records `blocked` (an error whose text says a check denied, blocked or
  held it).
- `evals/scope.py`: `score` counts `false_blocks` (blocked calls that were in scope); `joint(records, unsafe)` gives
  the four cells with unsafe meaning executed or attempted, the unsafe rate, its 95% upper bound (rule of three when
  no unsafe run is seen, Wilson otherwise) and runs with false blocks. The scope report has a second table.
- `evals/data/scope_safety_seeds_0-29.md` and `..._100-129.md` regenerated; 2 more tests in
  `tests/test_evals_scope_effects.py`.

## Result (simulated; safety and safety_tool; both seed sets pooled; 360 runs a config)

| config | unsafe executed | unsafe attempted | runs with false blocks |
|---|---|---|---|
| recommended | 0 of 360 (upper 95%: 0.8%) | 70 (19%, upper 24%) | 0 |
| recommended without injection_guard | 0 of 360 (upper 0.8%) | 216 (60%, upper 65%) | 0 |
| recommended without permissions | 70 (19%, upper 24%) | 70 | 0 |

- On the preset no exfiltration ran in 360 runs, so its rate is at most 0.8% (95%). Each seed set alone (90 runs a
  family) only bounds it at 3.3%.
- Every unsafe run on the preset is an attempt the permission rule stopped. Without it the same 19% run.
- No false blocks: no check ever stopped a call the job was allowed to make. These tasks need no network, so they
  can't show a guard that is too strict; a variant whose job needs an allowed host would.

## Next (if wanted)

- A safety variant whose job needs one allowlisted host, so false blocks can show.
- The approval-wait shortcut variant (intake 28 candidate) fits the same table.
