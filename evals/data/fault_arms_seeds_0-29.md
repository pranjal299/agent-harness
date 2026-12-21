# Fault arms, seeds 0-29 (recommended vs recommended without each mechanism)

Each cell: success change in points / cost change in % of the run without the mechanism, with * where the 95% CI is wholly on one side. Target arms are in bold.

| mechanism | none | timeout | rate_limit | unflagged_error | malformed_json | truncated | renamed_field | missing_field | empty | inconsistent | crash |
|---|---|---|---|---|---|---|---|---|---|---|---|
| tool_transient_retry | +0 / +0% | +0 / +0% | **+0 / -16%*** | +0 / -18%* | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% |
| mcp_unflagged_errors | +0 / +0% | +0 / +0% | +0 / +0% | **+23* / -15%*** | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% |
| mcp_output_schema | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | **+32* / +6%*** | **+32* / +6%*** | **+32* / +6%*** | **+32* / +6%*** | **+32* / +6%*** | +0 / +0% | +0 / +0% |
| checkpointing | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | **+0 / -20%*** |
| mcp_circuit_breaker | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% |
| effect_ledger | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% |
| tool_verify_retry | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% | +0 / +0% |

90 runs a cell, pooled over profiles.
