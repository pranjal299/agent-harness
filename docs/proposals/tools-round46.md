# Tools round 46: result fields for MCP tools (flag `mcp_result_fields`)

**Before:** an MCP tool that lists things returns every field of every item: bodies, URLs, avatar links, node ids. The task usually needs two or three of them. result_shaping then keeps the first 25 items and cuts at the output cap, so a long list loses its tail, not its padding. In the bench, a 40-issue list shows the model 11 issues.

**After:** every MCP tool that declares an outputSchema takes an optional `result_fields`, a list of dot paths such as `items.number` and `items.title`. The harness takes the argument out before calling the server and checks each path against the schema first; an unknown path is refused with the valid ones, before anything runs. Only those fields of structuredContent come back, one list item per line. The whole result is saved to `.harness/spill/<tool>_<n>.json`, and a note on the first line names that file, so another field costs a read_file instead of a second call, and an output cap cannot cut the pointer. The tool's description gets a short list of its field paths.

The ideas are MCP-SD's "abstract domains" (the model names what it wants and the rest is withheld) and the IETF ADOL draft's `requireOutput`, both from the ideas log, which report 83 to 93% fewer result tokens. A server that returns no structuredContent gets its text back with a note. Tools without an outputSchema, or that already take an argument named result_fields, are left alone.

A fix that came with it, in result_shaping: the cap cut at the last line break before the limit. On a long single-line result (compact JSON) that dropped nearly everything, leaving only the first line. It now cuts at a line break only when one falls in the last 20% of the kept text. The core `_postprocess` has the same pattern (already on the lead list).

## Evidence

Tests: 13 in tests/test_tools_result_fields.py (paths through arrays, projection, schema change only with the flag, server never sees the argument, all 40 items kept, full result saved and readable, unknown path refused before the call, comma string accepted, whole-object paths, no structured content, flag off, capped list keeps the pointer). Full suite 496 OK. Efficiency check: no regressions. Ablation full vs `-mcp_result_fields`: identical (18/18, 0.5433, 187 steps), since no eval family has an MCP tool with an output schema.

Bench (`python3 -m harness.tools.bench.result_fields`): list_issues returns N issues with 14 fields each; the task needs number, title, state and labels.

| issues | no shaping | shaping (today) | result_fields |
|---|---|---|---|
| 10 | 1823 tokens, 10 seen | 1839 tokens, 10 seen | 286 tokens, 10 seen |
| 40 | 7307 tokens, 40 seen | 2039 tokens, 11 seen | 944 tokens, 40 seen |
| 100 | 18276 tokens, 100 seen | 2039 tokens, 11 seen | 2038 tokens, 89 seen (cap) |

About 84 to 87% fewer tokens than the raw result, in line with the MCP-SD figure, and three to eight times as many items visible as today's shaping under the same cap.

## Asks for the lead

- An eval family with an MCP list tool that has an output schema, and a sim profile field for passing result_fields, so the ablation sees this.
- The same newline-cut fix in core `_postprocess`.
