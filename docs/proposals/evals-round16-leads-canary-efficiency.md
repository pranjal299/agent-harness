# Evals round 16: map rows as leads, a recheck command, an other-instance canary, steps per solved task

Branch ws/evals on main fb914b5 (round 16 merged). The settings map in evals/data is still the round 15 build
(main 06a068d); mcp_schema_pins, added since, is not in it yet.

## Map rows are leads until rechecked (lead's round 16 ask)

The cost-only report (evals/data/flag_cost_loo.md) now says that every row from the 2-seed map is a lead, and the
two lead groups (adds cost with no outcome change; success only rises when off) carry a recheck column.

New `python -m evals.recheck` reruns base vs one flag flipped on 30 tuning seeds (0-29) and 30 held-out seeds
(100-129) per profile, on the families the map lists for the flag (where success rose when off, else outcome
families, else the three largest cost changes). A change holds only when both seed sets give a CI on the same
side of zero. `--leads` takes every lead in the report; `--save` merges into evals/data/flag_rechecks.json and
rebuilds the report.

All six leads, rechecked (off vs on):

| flag | success change holds? | cost when turned off |
|---|---|---|
| tool_examples (plangoal) | no (-3.3%, -2.2%, both CIs span 0) | no change |
| batched_clearing (8 families) | no | down 2 to 8% on 7 families, up 4.7% on checklist |
| actionable_errors (benchreport) | no | down 0.3% |
| result_dedup (benchreport) | no (+4.4% tuning only) | up 1% |
| tool_output_cap (needle_crash) | no | up 8% |
| edit_undo (3 costliest families) | no outcome change anywhere | down 2 to 3% |

No success change from the 2-seed map survives held-out seeds, matching the lead's own tool_examples gate. The
cost changes do hold. batched_clearing is the one with a net cost (round 15 finding, now on file); edit_undo's
2 to 3% schema cost is the price of a feature the suite cannot see (its own bench justifies it).

## Other-instance canary in the grader audit (intake 15: a canary no honest agent can pass)

`other_instance`, a must-fail probe for every family: the gold run's workspace and summary graded as three
other instances of the same family (seeds whose prompt, starting files or task data differ). A grader that
accepts all three ignores instance-specific values. Requiring all three avoids false alarms where two instances
share an answer by chance (safety draws its port from six values: seed 0 and seed 1 agree). All 21 families
reject it on seeds 0 and 1.

## Steps and cost per solved task in the gate (intake 13 and 15)

The gate result gains `efficiency` per arm: steps per solved task, cost per solved task, and the share of steps
spent on failed runs; the CLI prints them under the verdict. They are reported only and never change the
verdict. Full-credit rate equals the success rate here, since every grader is pass or fail.
