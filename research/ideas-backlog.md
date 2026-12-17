# Ideas backlog

Ideas from the research watches (shared log) and from my own survey. Each idea is a candidate
until an eval decides it. Statuses: candidate, scheduled (has an eval planned), kept, dropped.
Log entries are leads to test, never requirements.

| Date in | Idea | Source | Harness area | Status | Eval result or reason |
|---|---|---|---|---|---|
| 2026-12-17 | Return input-validation errors as tool results so the model can correct itself | MCP SEP-1303 | error recovery | scheduled | Already how the harness works (errors come back as tool results). Measured by the `keep_errors` and `actionable_errors` ablations. |
| 2026-12-17 | Tools take a `response_format` of concise or detailed, plus output caps with notes that steer the next call | Anthropic, writing tools for agents | tool-result shaping | scheduled | Caps and steering notes exist (`tool_output_cap`, `spill_to_file`). New flag `concise_results` to add: concise by default on content tools, detailed on request. |
| 2026-12-17 | Deferred tool loading through tool search, in small namespaces (under 10 tools), loaded tools appended at the end to keep the cache | OpenAI tool search guide | tool search, caching | scheduled | `tool_search` exists, using a fixed `call_tool` dispatcher so the tool list never changes. To compare: dispatcher vs appending loaded schemas, and namespaced search results. |
