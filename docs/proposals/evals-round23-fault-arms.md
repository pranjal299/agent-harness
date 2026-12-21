# ws/evals round 23: off-target fault arms for the recovery mechanisms

Backlog row (intake 24, scheduled for ws/evals): match each recovery mechanism to the fault it fixes and test
off-target faults too, so a mechanism shows no harm where it should not act (Safe Continuation, arXiv 2612.02524).

## What changed in evals/

- `evals/tasks/mcpfaults.py`: `mcpfaults_arm(arm)` gives the family with one fault kind on all three faulted orders
  (`mcpfaults@timeout`, ... one per kind), no faults (`mcpfaults@none`), or no faults and an agent crash mid-run
  (`mcpfaults@crash`, resumed only with checkpointing). Orders, faulted ids, schema declaration and task id match
  the mixed family for the same seed, so arms pair by seed. The mixed family is unchanged.
- `evals/faultarms.py`: `TARGETS` (mechanism to the arms its own description says it acts on), `analyse`,
  `verdicts` (FAIL when an off-target arm shows success down or cost up with the 95% CI wholly on the harmful side
  on every seed set), and `python -m evals.faultarms --seeds 0-29 --save <path>`.
- `evals/userstyle.py`'s `style_family` also resolves `mcpfaults@<arm>`, so `evals.ablate` runs arm names.
  `FAMILIES` is unchanged.
- `evals/data/fault_arms_seeds_0-29.{md,json}` and `..._100-129.{md,json}`; `tests/test_evals_faultarms.py`.

## Result (simulated; recommended vs recommended without each mechanism; 3 profiles; 90 runs a cell; 13,860 runs)

All seven mechanisms pass: no off-target arm shows harm on either seed set. Every off-target cell is +0 success
and +0% cost, so none of them adds prompt tokens or steps where it has nothing to do.

| mechanism | its own arms (seeds 0-29 / 100-129) | off target |
|---|---|---|
| tool_transient_retry | rate_limit: cost -16% / -17% | no change; also -18% cost on unflagged_error (with mcp_unflagged_errors the error body is flagged, so it gets resent) |
| mcp_unflagged_errors | unflagged_error: success +23 / +29, cost -15% / -14% | no change |
| mcp_output_schema | the five shape faults: success +32 / +29, cost +6% / +4-5% | no change, incl. inconsistent (fits the schema) |
| checkpointing | crash: cost -20% / -21% | no change, incl. the fault-free arm |
| mcp_circuit_breaker | none (needs 3 temporary failures in a row; no arm has that) | no change |
| effect_ledger | none (this family only reads) | no change |
| tool_verify_retry | none (no write tool here) | no change |

mcp_output_schema acts only on the half of instances whose server declares a schema, so +29 to +32 points pooled is
about double within those. Its cost rises on its own arms because the model looks the order up again instead of
guessing.

## Things the lead may want to know

1. tool_transient_retry does not resend the timeout fault. That is by design (its docstring: a slow query tends to
   time out again; `tool_transient_retry.timeouts` turns it on). The fixture's timeout clears on the second call,
   so this arm says nothing about whether that default is right; a fixture where timeouts repeat would.
2. mcp_circuit_breaker has no target arm in any family I own. An "outage" arm (the server fails every call for a
   while, then recovers) would be its target and would show whether the cool-down costs more than it saves.
3. In the sim a mechanism can only harm off target if its trigger misfires on text it reads. These arms show no
   misfire. They cannot show a real model reacting badly to the mechanism's extra messages; a live run would.

## Next for ws/evals (if wanted)

- Outage arm for mcp_circuit_breaker; repeating-timeout arm for the timeouts setting.
- Effectful arms (a send tool with a crash after the send) for effect_ledger and tool_verify_retry, from the
  catalog family's send step.
