# Round 6: how much of the success difference is model, harness, or both

Asked for after the ShellBench note (53,100 real runs, 5 harnesses, 12 models, 3 effort levels:
model 95.7% of pass-rate variance, harness 0.36%). That figure is an unchecked claim from the
papers watch; we use it as a yardstick, not a fact.

## What changed in the report

- New section "How much is model, how much is harness": a two-way sum-of-squares split of
  episode success into model (profile), harness (config), their interaction, task, and the rest
  (seed-to-seed and repeat noise), on the task instances that every arm ran. Shown for all arms
  and again without the bare harness (configs starting with `minimal` or `+`).
- Cost per run and mean simulated time now sit beside pass rate in every headline: Configs cells
  read `success [CI], pass^k · $cost · Ns`, and the Verdicts table has cost and time columns.
- Code: evals/report.py (variance_breakdown, _variance_lines); tests: tests/test_evals_variance.py.

## Results

| run | arms | model | harness | interaction | task | rest | harness success range |
|---|---|---|---|---|---|---|---|
| r3m6 (62k episodes) | all 68 configs | 7% | 7% | 0% | 40% | 47% | 28% to 92% |
| r3m6 | without bare harness | 7% | 2% | 0% | 43% | 48% | 56% to 92% |
| r5_verify (2,052) | all 6 configs | 4% | 38% | 1% | 13% | 45% | 23% to 95% |
| r5_verify | without bare harness | 5% | 13% | 1% | 22% | 60% | 63% to 95% |

## What it means

- Our three sim profiles span far less than real models do (model share 4 to 7% here vs 95.7%),
  so any harness share we measure is inflated relative to a mix of real models. The simulated
  gains are best read as "which direction, and roughly in what order", not as points that will
  show up on real models.
- Interaction is near zero in both runs: a feature's effect is about the same on weak, mid and
  strong profiles. That is the sim's assumption more than a finding; ShellBench-style runs could
  show real interaction (e.g. planning helping weak models only, as one paper in the log claims).
- Most variance is task and noise. Leave-one-out flags among the 67 non-bare configs move success
  by at most a few points each, which matches the "harness 0.36%" order of magnitude once model
  spread is real.
- The one harness effect that is large in both runs is removing the verifier (r5: 94% to 63%).
  It is the first candidate for a paid real-model check, if Pranjal wants one.
