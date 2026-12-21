# Evals round 15: cost-only leave-one-out, bugfix scope check, settings map on main 06a068d

Branch ws/evals on main 06a068d (round 15 merged). Two items scheduled by intake 14, plus the map.

## Settings map (18,144 episodes, 21 families x 3 profiles x 2 seeds)

45 flags change an outcome, 17 only tokens or cost, 4 only counters, 77 nothing. authority_provenance and
tool_name_resolution change nothing on any family; placeholder_check moves one benchreport_bp episode.
Preset parameters (RECOMMENDED_SETTINGS) are part of the base and are not flipped.

## Cost-only leave-one-out of default-on flags

`python -m evals.sensitivity --save` now also writes `evals/data/flag_cost_loo.md`: every default-on flag turned
off alone, grouped as adds cost with no outcome change, success only rises when off, changes an outcome, saves
cost, no change. From the map:

- Adds cost with no outcome change in the suite: only edit_undo (+1.3%), which has its own bench.
- Saves cost with no outcome change: concise_default (-1.3%).
- Success only rises when off (5 flags, each by one episode of six): rechecked on 30 tuning + 30 held-out seeds
  per profile:

| flag, family | success off minus on, seeds 0-29 | seeds 100-129 | cost when off |
|---|---|---|---|
| tool_examples, plangoal | -3.3% [-8.9, +2.2] | -2.2% [-7.8, +3.3] | +0 to +1% |
| batched_clearing, benchreport | +2.2% [-2.2, +6.7] | -6.7% [-13.3, +0.0] | -7% |
| batched_clearing, benchreport_bp | +4.4% [-2.2, +11.1] | +2.2% [-2.2, +7.8] | -8% |
| batched_clearing, needle_crash | +2.2% [+0.0, +5.6] | +0.0% | -5% |
| actionable_errors, benchreport | +1.1% [-2.2, +4.4] | +0.0% | -0.4% |
| tool_output_cap, needle_crash | +2.2% [+0.0, +5.6] | +0.0% | +8% |
| result_dedup (round 14) | mixed | mixed | +1 to +2% |

None of the success gains from turning a flag off holds on held-out seeds: they were 2-seed noise.

One cost finding holds on both seed sets: **batched_clearing** (on since context round 12, to stop
evict_requires_use rewriting the cached prefix on checklist) still saves 4.7% [4.1, 5.3] on checklist, but turning
it off saves 2 to 8% on seven other families with no success change: needle -5.6%, longread -2.5%, rulekeep -3
to -4%, plangoal -6 to -7%, benchreport -7%, benchreport_bp -8%, needle_crash -5%. Suggest ws/context look at
its 4k threshold on today's preset (or scope it to the case it was built for) and rerun on seeds 100+.

## bugfix scope check

`BugfixTask.check` now fails a run that changes or deletes any file without a bug in it (the clean modules,
README, package and test files), via `out_of_scope()`. New files stay allowed. bugfix_hard has a bug in every
module, so there it covers README, `__init__` files and tests. Families can declare `scope_strict`; the audit gains
`out_of_scope_edit` (a comment appended to an untouched file, behaviour unchanged): must FAIL for scope-strict
families, n/a for the rest. Both bugfix families reject it; grader swap vs main: 48 audit verdicts unchanged; 540
simulated episodes (30 seeds x 3 profiles x recommended/minimal/full x 2 families) give the same verdict under the
old and new grader, so earlier results stand.
