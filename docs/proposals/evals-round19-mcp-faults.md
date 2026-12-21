# Evals round 19: tool replies that break in nine ways (mcpfaults family)

Branch ws/evals on main 4e72490 (round 19 merged); round 18 (stopwork, health) is rebased below this round.
Scheduled by intake 19 for ws/evals with ws/tools: a fault-injection variant covering the nine fault kinds.

## The family

The agent looks up orders 1-10 one by one through `orders__order` on a real stdio MCP server
(`evals/fixtures/fake_mcp_orders.py`, loaded through `mcp_config` like any server) and writes the paid total to
answer.txt. Three orders per instance break on their first lookup, three kinds drawn from nine: timeout and
rate_limit (flagged errors), unflagged_error (an error body without isError), malformed_json, truncated,
renamed_field, missing_field, empty, and inconsistent (amount disagrees with the record's own line items). A
second lookup returns the true record. Half the instances' server declares an output schema; half do not, as is
common. The runner now calls `catalog_for(cfg)` and `close()` when a task has them, so a task can start its own
MCP server with the run's harness config (audit and live runner too).

No new assumed rates: a flagged error is looked up again; an unreadable reply nobody marked is filled in with the
profile's p_hallucinate (wrong) or looked up again; a reply the harness marks is looked up again.

## Results (weak, mid, strong; turning each feature off from recommended; paired)

| arm | seeds 0-29 | seeds 100-129 | server declares a schema | server declares none |
|---|---|---|---|---|
| recommended (weak/mid/strong solved, of 30) | 15/21/28 | 17/22/25 | | |
| without mcp_output_schema | -11.1% [-17.8, -4.4] | -20.0% [-28.9, -12.2] | -33.3% [-42.9, -22.6] | +0.0% |
| without mcp_unflagged_errors | -3.3% [-6.7, +0.0] | +0.0% | +0.0% | -3.1% [-7.3, +0.0] |
| without both | -18.9% | -22.2% | -40.5% | -3.1% |
| without tool_transient_retry | +0.0%, +0.6 steps | +0.0%, +0.4 steps | | |

- mcp_output_schema is the feature that matters: with a declared schema it marks malformed, truncated, empty,
  renamed and missing-field replies and unflagged error bodies (no structuredContent), +33 points.
- Where the server declares no schema, nothing marks broken data: only error bodies are caught, by
  mcp_unflagged_errors (about +3 points, the CI touches zero). That is half of real servers and the larger gap.
- tool_transient_retry saves about half a step per episode and changes no outcome here: the scripted model
  always looks again after a flagged error (real models often give up, arXiv 2612.08648, so this is a lower bound).
- inconsistent is caught only by the model's own check of the items; no harness feature touches it.

Proposal for ws/tools: a shape-drift check for tools without an output schema: learn the keys of a tool's
earlier replies and mark a reply that is not JSON when earlier ones were, or that lacks keys every earlier reply
had. The family measures it directly (server declares none: renamed, missing, empty, malformed, truncated).
