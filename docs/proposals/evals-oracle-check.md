# Gold-solver check for every eval family (ws/evals, round 4)

`evals/simmodel.py` has a fourth profile, `oracle`: no context rot and no failure draws. It is not for
ablations. `tests/test_evals_oracle.py` runs every family in FAMILIES with it under `full` and `minimal`
and requires 100%, so a broken oracle, grader or step limit shows up as a failing test instead of as a
harness effect (the "gold solver" practice from inspect_evals, in the research log).

Result on main 9070847: all families pass both configs except `planmaze`, which raises
`KeyError: 'oracle'` because `harness/planning/bench/tasks.py` reads `self.anchor[view.profile.name]`.

Ask for ws/planning: `self.anchor.get(view.profile.name, 0.0)` (as `CRITIC_DETECT.get` already does), then
drop `planmaze` from `KNOWN_UNSUPPORTED` in the test. New families should pass this test before they are
added to FAMILIES.
