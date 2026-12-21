# Tools round 85: tool name resolution

**Flag:** `tool_name_resolution` (on by default; acts only on a call to a name that does not exist or is
not loaded, which fails without it).
**Files:** harness/tools/names.py, harness/tools/bench/names.py, tests/test_tools_names.py.

## Idea

Models call tools by almost-right names: other case, dashes or dots, camelCase, an MCP tool without its
`server__` prefix, a catalog tool's exact name before search_tools has loaded it. PayPal's gateway found
most production calls name a tool exactly, and resolving exact names before search raised Hit@1 from 36%
to 74% (ideas log, Dec 18). Without this, the loop answers "Unknown tool" plus the whole tool list.

- Exact catalog or MCP name, not loaded: load it and run it.
- One tool matches after normalization (case, separators, camelCase, missing namespace or server): a
  read-only tool runs under its real name, with a one-line note in front of the result; a tool that can
  act is not run, and the model is told the exact name.
- No match or several: up to 5 suggestions (shared words, then spelling closeness), never run.
- No edit-distance execution: lookalike siblings (send_invoice vs send_reminder) only ever get suggested.
- Tools the harness keeps hidden until unlocked (sql_query before a JSON spill) are left alone.

## Results

Bench: catalog eval's 150 tools (lookalike siblings, deferred) plus 8 MCP-style tools; 40 targets,
272 calls under 8 name variants. Seed 0 was used to build the suggestion ranking; seed 1 was not.

| seed | flag | wrong tool run | target reached (non-typo) | typo: target suggested | mean error text |
|---|---|---|---|---|---|
| 0 | off | 0/272 | 0/232 | 0/40 | 213 chars |
| 0 | on | 0/272 | 232/232 | 40/40 | 303 chars |
| 1 | off | 0/272 | 0/232 | 0/40 | 213 chars |
| 1 | on | 0/272 | 232/232 | 39/40 | 313 chars |

"Reached" means the target ran, or (for a tool that can act) the error named it exactly.

18-family evals: identical with and without (138/162, cost 25.272, 3613 steps); the simulated models
never misname a tool, so the flag never fired. Suite 935 OK; efficiency check clean.

## For the lead

1. SimModel has no name-mangling behavior, so this (like tool_call_rescue) can't show in the families. A
   `p_misname` knob on weak profiles, drawn from the bench's variants, would measure the turns it saves.
2. The note in front of a resolved read result is a few dozen characters; worth keeping, since it teaches
   the model the real name for later calls.
