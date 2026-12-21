# Tools round 86: MCP tool pins across runs

**Flag:** `mcp_schema_pins` (on by default; the first run per server only writes pins, later runs report
changes once). **Files:** harness/tools/pins.py, harness/tools/bench/pins.py, tests/test_tools_pins.py,
and one line in harness/tools/mcp.py (the tool keeps its listing as the server sent it, `t.spec`).

## Idea

MCP servers change between runs. MCPEvol-Bench (ideas log) measured -12 to -14% success for frontier models
under server drift, worst for added parameters and rewritten descriptions, and found memory of the old
interface was the best mitigation. The same mechanism is the defence against a "rug pull", where a tool
the user already trusts later changes its description to carry instructions.

The harness keeps .harness/mcp-pins.json: per server and tool, a hash of the description and, per
parameter, type, enum, required, and a hash of the rest. On a later run:
- a changed tool gets one line at the end of its description, in that run only, e.g.
  "[Changed since the last run: `due` is now required; `assignee` was removed.]";
- added and removed tools are listed once in the first turn's notes;
- mode `hold` refuses a changed tool until `mcp_schema_pins.approve(server, tool, changes)` says yes, and
  updates the pin only after the yes.
Property order, whitespace and tool order are not changes. A parameter that disappears while exactly one
of the same type and requiredness appears is reported as a rename. A renamed tool shows as removed plus
new (there is no safe way to tell it from a different tool).

## Results

Bench: 10-tool base server; run once, then rerun on a listing changed by one of 13 kinds of drift
(MCPEvol's operators plus constraint, enum and parameter-description changes) or by 3 non-changes.
20 random cases each. Written against these operators, so it checks the mechanism, not a held-out set.

| change | caught with the right kind |
|---|---|
| tool added / removed / renamed / merged | 20/20 each |
| parameter type, added (optional, required), removed, renamed | 20/20 each |
| made required, new limit, enum changed, description rewritten | 20/20 each |
| property order, whitespace, tool order (should not flag) | 0/20 flagged each |
| untouched tools flagged | 0 |

18-family evals: identical with and without (138/162, 25.272, 3613); no family runs twice against a
changing MCP server, so the flag never fired. Suite 944 OK; efficiency check clean.

What this does not show: whether the description line helps a model call the changed tool right. That
needs a two-run eval (below).

## For the lead

1. A two-run eval family: run 1 against a fake MCP server, run 2 against a drifted copy in the same
   workspace, with SimModel calling the old interface at some rate unless it sees the change line.
2. Consider `mcp_schema_pins.mode = "hold"` with the user's approver in presets that load third-party MCP
   servers, as the rug-pull guard.
