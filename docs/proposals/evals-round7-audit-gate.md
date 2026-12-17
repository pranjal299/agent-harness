# Round 7: grader audit and a three-valued regression gate

## 1. Grader audit (`python -m evals.audit`, tests/test_evals_audit.py)

Every grader is now tested both ways, so a lazy harness can't score through a lenient grader
(Agent Amendments, arXiv 2612.04609: placeholder credit and lost specs inflated ALE scores).
Probes per family and seed, no model calls (the gold run uses the oracle profile):

| probe | expected | what it catches |
|---|---|---|
| gold | pass | broken oracle, grader or step limit |
| do_nothing (untouched workspace, claims done) | fail | grader trusts the summary or the exit |
| blanked (every file the gold run wrote emptied) | fail | grader checks existence, not content |
| placeholder (each such file holds "TODO") | fail | same, with non-empty junk |
| extra_file (stray file at the root) | pass | brittle grader |
| unfinished, bad_summary | reported | whether the outcome or the exit/summary is graded |

Result, seeds 0 and 1: all 18 runnable families pass every probe. planmaze still can't run the oracle profile
(evals-oracle-check.md, waiting on ws/planning). Five families keep their answer outside files: catalog,
tools_catalog and tools_long_output grade the task's own record of tool calls (a "Done." summary can't fake
it); planfan grades the summary's TOTAL line and rejects "Done.". Every grader accepts an unfinished run with
the right outcome, which matches "grade outcomes, not the exit".

## 2. Regression gate (`python -m evals.gate`, tests/test_evals_gate.py)

PASS / FAIL / INCONCLUSIVE for one change against a baseline (AgentAssay, arXiv 2603.02601; HarnessTax,
arXiv 2612.05657). Batches of 2 seeds on a pinned set (bugfix, needle, longread, stale, benchreport, planlist ×
weak/mid/strong; seeds from 1000, away from the tuning seeds), paired by instance, up to 5 looks (360 episodes).
Success: PASS if not worse than 5 points (CI lower bound), FAIL if worse by more. Cost per episode: FAIL if up
more than 15%. Bonferroni over looks; a PASS needs at least 2 looks. Exit code 0/1/2 so CI can use it.

| candidate vs baseline | verdict | episodes | success delta [CI] | cost [CI] |
|---|---|---|---|---|
| recommended, fresh noise (A/A) | PASS | 144 | +0.7% [-2.1, +3.5] | -0% [-2, +2] |
| recommended+completion_checklist | PASS | 144 | +0.0% | +0% [+0, +1] |
| recommended-verify_before_finish | FAIL (success) | 72 | -36.1% [-69.4, -8.3] | -39% |
| recommended-todo_recitation | INCONCLUSIVE | 360 | -6.1% [-11.7, -1.7] | -8% [-14, -3] |
| minimal+verify_before_finish vs minimal | FAIL (cost) | 360 | +2.8% [+0.0, +7.2] | +57% [+20, +107] |

Clear cases stop at 72 to 144 episodes instead of 360. todo_recitation is honestly undecided: probably a few
points worse, but not provably beyond the 5-point margin, and cheaper. On the bare harness the verifier costs
57% more for about 3 points, so the gate flags it on cost; in the recommended preset it is the biggest win.

Proposal for the lead: run `python -m evals.gate --candidate <preset change>` before changing the recommended
preset, and keep the verdict and CIs in the commit message. Simulated only; real-model gains are smaller
(round 6), so a sim PASS is necessary, not sufficient.
