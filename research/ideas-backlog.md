# Ideas backlog

Ideas from the research watches (shared log) and from my own survey. Each idea is a candidate
until an eval decides it. Statuses: candidate, scheduled (has an eval planned), kept, dropped.
Log entries are leads to test, never requirements.

| Date in | Idea | Source | Harness area | Status | Eval result or reason |
|---|---|---|---|---|---|
| 2026-12-17 | Return input-validation errors as tool results so the model can correct itself | MCP SEP-1303 | error recovery | scheduled | Already how the harness works (errors come back as tool results). Measured by the `keep_errors` and `actionable_errors` ablations. |
| 2026-12-17 | Tools take a `response_format` of concise or detailed, plus output caps with notes that steer the next call | Anthropic, writing tools for agents | tool-result shaping | scheduled | Caps and steering notes exist (`tool_output_cap`, `spill_to_file`). New flag `concise_results` to add: concise by default on content tools, detailed on request. |
| 2026-12-17 | Deferred tool loading through tool search, in small namespaces (under 10 tools), loaded tools appended at the end to keep the cache | OpenAI tool search guide | tool search, caching | scheduled | `tool_search` exists, using a fixed `call_tool` dispatcher so the tool list never changes. To compare: dispatcher vs appending loaded schemas, and namespaced search results. |
| 2026-12-17 | Distil skills from traces labelled success or failure instead of storing raw traces; skill choice degrades with big pools of look-alike skills | arXiv 2608.14036 | skills, memory | candidate | For ws/context (memory) with ws/evals: needs a multi-episode task. The look-alike pool finding also argues for testing the skills family with near-duplicate skills. |
| 2026-12-17 | Efficiency regression tests on pinned tasks (tokens, turns, tool calls), since scaffold changes raise cost without raising accuracy | HF papers 2607.03691 | evals, observability | kept | Built as tests/test_efficiency.py: 6 pinned simulated episodes; fails when input tokens, steps or tool calls grow more than 10% or success is lost. Families join the pin list as ws/evals adds them. |
| 2026-12-17 | Evict context by typed episodes (exploration vs action) instead of summary compaction | HF papers 2606.11213 | context management | candidate | For ws/context: compare against clearing plus compaction on the needle and bugfix families. |
