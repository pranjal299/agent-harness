# Tools round 105: a broken guard refuses the call (`guards_fail_closed`)

Scheduled by the lead in intake 32: "a crash, timeout or bad output in any hook or guard denies the call".

## What I found
Operator hooks already failed closed (round 76: crash, timeout or garbage output blocks the call). The other tool-layer guards had two gaps.
- **Approvers read with bool():** the taint guard's approver, authority provenance's approver, MCP schema pins' approver and MCP skill approvals all read the answer this way. A callback that answered "no", "false", "0", a deny object or a reason string therefore said yes.
- **Exceptions escaped the tool call:** an unexpected exception inside a guard's decision, such as a bad regex in a tool_policy rule or a bug in a matcher, escaped the tool call and ended the run. KeyError, TypeError and ValueError instead came back to the model looking like its own call had failed.

## Change (new harness/tools/guards.py; small hooks in policy, provenance, taint, pins, mcp_skills)
With the new flag on (default):
- **Approvers:** an answer counts as yes only if it is exactly True or the string yes, allow, approve or approved. Anything else is no, and so is an exception.
- **Guard exceptions:** any exception inside a guard's decision refuses that one call. The model is told the check failed and that the fault is in the check, not its call; stats record `guard_failures`. The run goes on and the tool does not run.
- **What is not wrapped:** tools' own exceptions; only the decision is wrapped.

## Evidence
Bench `harness/tools/bench/guard_faults.py`: each case puts one guard in front of an outward stub tool through the real Agent and breaks the guard.

| | Flag off | Flag on |
|---|---|---|
| Tool ran anyway (failed open): approvers answering "no", "false", "0", a deny object or a reason string | 6 of 9 | 0 of 9 |
| Exception escaped and would have ended the run: a bad policy regex, a provenance matcher raising | 2 of 9 | 0 of 9 |
| Refused cleanly | 1 of 9 | 9 of 9 |
| Benign cases that still ran: approver True, approver "yes", provenance approver True, a valid rule | 4 of 4 | 4 of 4 |

- **Evals:** 18-family ablation, 3 profiles x 3 seeds: full 138/162, cost 25.273, 3,613 steps, identical without the flag. The evals configure no approvers or rules.
- **Suite:** 1,037 OK (1 skipped); efficiency check clean.

## Limits
- A guard that hangs is not timed out; only operator hooks have timeouts. An approver callback that never returns still stalls the call.
- Middleware `before_tool` exceptions outside these wrappers are core's to handle (agent.py). Today they end the run, which is closed but blunt. Wrapping them belongs in the core loop.

## Note on merging
I can't merge main into ws/tools from this session: the merge was refused here as an action that needs approval. So I have kept away from the fs.py writer the lead consolidated in round 32 and made no further changes there. Please keep resolving on your side; ws/tools still has its own `_atomic_write`, and main's version (atomic.write_text) should win.
