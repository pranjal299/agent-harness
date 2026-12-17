# Tools round 14: check MCP results against the tool's outputSchema

MCP 2025-06-18 lets a tool declare an outputSchema; servers MUST return structuredContent that
conforms, and clients SHOULD validate it. The client passed structured results through
unchecked, so a broken server could feed code-mode scripts and the model fields that are
missing or of the wrong type.

## The switch: `mcp_output_schema` (on by default)

- After a successful call to a tool with an outputSchema, structuredContent is checked with the
  harness's own validator (no type coercion). Missing structuredContent counts as a mismatch.
- On a mismatch the result still comes back, with one line telling the model not to rely on
  its fields; `mcp_bad_output` is counted. `mcp_output_schema.strict` turns it into a tool error.
- Tools without an outputSchema are untouched.

## Evidence

Behavioural tests with a fake server tool whose `mode=bad` breaks its declared shape
(tests/test_tools_mcp_refresh.py, McpOutputSchemaTest): a good result passes untouched, a bad
one is flagged and counted, strict mode raises, and the switch off leaves results as they were.
No simulated family uses MCP, so agent evals are unchanged; the full suite (152 tests) passes.

Default is the warning, not the error: the text part is often still useful, and an error would
push the model to retry a server that will keep returning the same shape.
