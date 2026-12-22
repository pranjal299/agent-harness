# Evals round 42: passes that stopped at a limit (stopped-state vs submitted-only scoring)

Simulated runs only. Prompted by round 39 (the configured taint guard's runs were credited as passes while 55-63% of
them ended at the step cap) and by the stopped-state scoring idea in the ideas log (Quantiphi, 2612.06816: graders that
credit the state where a step limit halts a run can flip rankings against submitted-only scoring).

## Check
On the round 38 map runs (29,400 episodes: the preset and every one-flag flip, 28 families, 2 seeds x 3 profiles),
how many passes ended at a limit (step cap, budget, timeout), and would scoring those as failures change any flag's
effect on any family? Data: evals/data/unfinished_passes_round42.txt.

## Result
- 170 of 24,606 passes (0.7%) did not finish. On the preset, one pass in the whole suite (bugfix_hard).
- 0 of 4,872 flag x family cells change direction between the two scorings. 17 move by 15+ points, all in 6-run cells
  where one run is 17 points.
- So the suite's grading is safe from this failure mode today; the simulated policies finish when their work is done.
  The exception is an arm that blocks the agent's own steps (round 39), where the state grader hides the problem.

## Change
The gate now prints, beside the exit reasons, how many passes stopped at a limit in each arm (only when there are
any), so a candidate that wins by passes the grader credits after a cut-off run is visible. No verdict change.
tests/test_evals_gate_unfinished.py.
