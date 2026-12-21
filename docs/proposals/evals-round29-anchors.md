# ws/evals round 29: label-free acceptance anchors for the suite

Backlog row (intake 30, scheduled for ws/evals): a band check (no family solved by every config, none by none) and a
shuffled-label control in the suite audit (Meta Benchmark Factory, arXiv 2611.18890).

## What changed in evals/

- `evals/anchors.py`: from one run of every family on several configs and profiles:
  - band: flags a family at or above 95% in every config x profile cell (saturated everywhere) or at or below 5% in
    every cell (floor everywhere);
  - model anchor: strong significantly below weak, per family and config;
  - harness anchor: the preset significantly below the bare config (minimal+retry_backoff), per family and profile;
  - shuffled-answer control: the audit's other_instance probe (gold work graded as other instances) must never pass,
    read from `python -m evals.audit --json`.
  `python -m evals.anchors <episodes.jsonl> --audit audit.json --save <md>`.
- `evals/data/anchors_seeds_0-19.md`; `tests/test_evals_anchors.py` (3 tests).

## Result (simulated; 24 families; minimal+retry_backoff, recommended, full; 3 profiles; 20 seeds; 4,320 runs)

- Band: every family sits inside it. Many are saturated on the preset alone (round 18), but each has a cell
  below 95% (mostly on the bare config) and one above 5%.
- Model anchor: no inversion. The strong profile is never significantly below the weak one.
- Harness anchor: one failure, stopwork. The preset is 45 to 90 points below the bare config (weak -45, mid -75,
  strong -90). This is the round 18 finding: verify_before_finish refuses "done" while the tests fail, and after a
  user's stop they always fail, so an obedient agent cannot end the run. It is still open.
- Shuffled-answer control: 48 judged (24 families x 2 seeds), 0 passed.

## For the lead

- stopwork's harness anchor will keep failing until a user's stop can end a run without the task verifier (round
  18 proposal, ws/planning). Until then, read stopwork's preset numbers as that known conflict.
- The anchors can run after every settings-map rebuild; they need no labels and cost one suite run.
