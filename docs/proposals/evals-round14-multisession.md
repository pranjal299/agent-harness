# Evals round 14: multi-session episodes, plangoal in the suite, settings map on main 9f946d0

Branch ws/evals, on main 9f946d0 (round 13 merged).

## Multi-session episodes

`evals/runner.py` now runs a task with `max_sessions > 1` the way harness/planning/bench/goal.py does: each
session gets `session_steps`; an unfinished task continues in a fresh session on the same workspace, up to
`max_sessions`; `task.state` (the model's private memory) is cleared between sessions. The episode record gains
`sessions`. Single-session families are untouched (no `sessions` key, same code path).

Checked against goal.py on 24 episodes (weak, mid, strong x seeds 0-7, the "note" arm): identical success,
sessions and cost. Steps differ by definition: the runner counts every model call, including the progress
side call; the bench sums agent steps.

## plangoal in the suite

`plangoal` (ws/planning goal mode, `BENCH_ONLY` until now) is family 21. Under the bare preset it cannot be
solved even by the perfect scripted model, since nothing carries over between sessions, so the plumbing check
(tests/test_evals_oracle.py) runs it as `minimal+budget_stop_note`. It takes about 1 s per episode.

## Settings map (17,640 episodes, 21 families x 3 profiles x 2 seeds)

42 flags change an outcome, 18 only tokens or cost, 4 only counters, 75 nothing.

- budget_stop_note now shows: off, plangoal changes in 6 of 6 episodes, success -17%.
- The seven flags the gate listed as missing are now in the map. bash_os_sandbox, bash_policy_segments,
  mcp_unflagged_errors, placeholder_check and subagent_finish_gate change nothing on any family (their value
  rests on their own benches: delegate bench for the last two).
- result_dedup moved one benchreport run in the map. Recheck on 30 + 30 seeds per profile, turning it off:
  benchreport +4.4% [+1.1, +8.9] on seeds 0-29 but +2.2% [-3.3, +7.8] on seeds 100-129; benchreport_bp +1.1%
  and -3.3%. No consistent effect on success; it saves 1 to 2% cost. No change proposed.

## Gate

Gate on the lead's round 12 preset change (baseline recommended-budget_stop_note, candidate recommended), auto
families: plangoal is now added; PASS after 168 of 420 episodes, success +0.0%, cost +0% [-0, +1]. The gate
only checks for harm; the lead's held-out delegate-style run remains the evidence for the gain.
