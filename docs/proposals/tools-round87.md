# Tools round 87: per-tool experience notes across runs

**Flag:** `tool_experience_notes` (on by default; writes nothing until a call fails the harness's own
argument check). **Files:** harness/tools/experience.py, harness/tools/bench/experience.py,
tests/test_tools_experience.py, and a small hook in harness/tools/strict.py (a refusal there returns from
before_tool, which skips every after_tool, so strict now tells interested middleware).

## Idea

Agents repeat the same argument mistakes run after run. Per-tool notes read before the next run helped
where the tool reports the error (Pallas14: 16/30 vs 8/30, p=0.035), and descriptions rewritten with
what-not-to-do lines from a failure log took one production MCP server from 60% to 85% (AIRun); both in
the ideas log.

When the harness refuses a call's arguments (strict_schema or the core check), or strict_schema drops an
argument the tool doesn't have, each problem is recorded per tool in .harness/tool-notes.json as a kind:
missing, wrong type (sent as X, not Y), not an allowed value, unknown argument, outside limits, wrong
format. The note text is built from templates; values are never kept, and nothing from a tool's own
output is copied. Later runs add one line to the tool's description, at most 3 kinds, most frequent
first: "[Earlier runs: calls failed because `due` was missing (2 times).]". Kinds unseen for 20 runs, or
whose parameter left the schema, are dropped.

## Results

Bench (mechanism check; no simulated model reads descriptions): 3 tools with required fields, types,
enums, limits, patterns and closed argument lists; each valid call broken one way and refused by the real
Agent; seeds 0 and 1.

| | seed 0 | seed 1 |
|---|---|---|
| right kind recorded for the right parameter | 20/20 | 20/20 |
| next run's line names the parameter | 20/20 | 20/20 |
| bad value found in the note file | 0/20 | 0/20 |
| mean line length | 59 chars | 59 chars |

18-family evals: 138/162 both ways; cost 25.273 with vs 25.272 without, 3613 steps both. The families
recorded 57 argument problems; one episode ran again in a workspace with notes and got one line.
Suite 952 OK; efficiency check clean.

Not shown: whether the line cuts repeat mistakes. The simulated models' argument errors are random per
call, not habits, so the families can't show it.

## For the lead

1. A SimModel habit knob (the same argument mistake per tool and profile, dropped when the description
   names that parameter in an "Earlier runs" line) plus a multi-run family would measure the turns saved.
2. Argument names the model invents are kept as names (identifier characters only, 80 at most); if that
   is a concern for a deployment, turn off `unknown` kinds with a later option.
