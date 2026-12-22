# Tools round 109: approvers that do not answer

Closes the open limit from round 105: guards_fail_closed handled approvers that crash or give an unclear
answer, but an approver that never answers (a stuck prompt, a hung network call to an approval service) held
the run forever. The harness invariant-card paper in the ideas log (2611.19960) and the gate-failure study
(2612.16477) both count a timeout as a third outcome that must be mapped to deny.

## What it does (harness/tools/guards.py, flag guards_fail_closed, no new flag)
- `guards.ask(agent, approver, *args)` calls the approver in a background thread and waits at most
  `guards_fail_closed.approver_timeout_s` seconds (default 300; 0 turns the limit off). No answer in time is
  a no: the call is refused, the run goes on, stats approver_timeouts. A late answer is ignored.
- Python cannot stop the stuck thread, so while it is still out, later asks to the same approver are refused at
  once (stats approver_busy) rather than piling up threads; once it ends, asks go through normally.
- Exceptions from the approver pass through to the caller's existing fail-closed handling.
- Wired into the four approvers: taint_guard, authority_provenance, MCP schema pins, MCP skill approvals.

## Evals (harness/tools/bench/guard_faults.py run_timeouts; a hang is a 2 s sleep that ends in a yes)
| case | flag off | flag on |
|---|---|---|
| taint approver hangs | ran after 2.47 s (a real hang never returns) | refused after 0.31 s |
| provenance approver hangs | ran after 2.10 s | refused after 0.31 s |
| taint approver answers in 0.02 s | ran | ran |
| provenance approver answers in 0.02 s | ran | ran |
The round 105 cases are unchanged: faults refused 9/9 on, benign 4/4 ran.

Suite 1060 OK (1 skipped), efficiency clean, 18-family ablation full vs -guards_fail_closed identical
(138/162, 25.273, 3613 steps).

## Limits
- The default of 300 s suits a person answering a prompt; an automatic approval service can use a few seconds.
- A stuck thread lives until the approver returns or the process exits.
- The refusal text is each guard's usual "not approved"; the stats say it was a timeout.
