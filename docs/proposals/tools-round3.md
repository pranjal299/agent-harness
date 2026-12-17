# Tool layer, round 3: what not to build, and MCP over HTTP

Branch `ws/tools`, rebased on main dff5bf2 (main's repeatable-eval fix makes every result here
deterministic: an A/A pair of identical configs gives 0 paired differences).

## No harm across the suite

All seven families on main (bugfix, needle, needle_crash, longread, planlist, planfan,
planmaze), 20 seeds, 3 profiles: `full` against `full` with strict_schema, result_shaping,
concise_default and tool_search_namespaces all off gives 0 paired wins and 0 paired losses on
every profile. These families use only core tools, so the tool layer's switches neither help
nor hurt them; the evidence for each switch is in rounds 1 and 2.

## Measured, not built

- **Mixed parallel batches** (run the reads in a batch concurrently even when the batch also has
  a write, with writes as barriers). Across 5,893 turns of all families and profiles, no turn
  had two adjacent read-only calls in a batch that also wrote; the mixed batches seen are
  write+todo_write (planlist) and finish+read. The core's all-read-only rule loses nothing here.
  Revisit if a live-model trace shows [read, read, edit] turns.
- **Deduplicating repeated reads.** Identical read-only calls with no write in between are 0
  to 3% of calls per family, mostly `list_dir` from the simulator's wandering, which returns
  little text. Not worth the risk of a stale answer.
- **Fencing MCP results as untrusted data.** result_shaping does it, but the simulator decides
  whether to follow an injection from the system prompt alone, ignoring wrappers, so no eval
  here can show the fence's effect. Suggestion for ws/evals: an injection family where the
  payload arrives through a catalog or MCP tool, with the simulator's follow probability lowered
  only when the payload sits inside an untrusted-data fence, or a live-model check.

## Built: MCP streamable HTTP transport

`MCPHTTPClient(url, name, headers)` in `harness/tools/mcp.py`, same interface as the stdio
`MCPClient` (list_tools, call_tool, as_tools):
- POSTs each JSON-RPC message, accepts a JSON body or a text/event-stream reply, and answers
  server pings that arrive inside the stream
- keeps the Mcp-Session-Id from initialize and sends MCP-Protocol-Version afterwards; on a 404
  for a known session it initializes again once and retries; DELETE ends the session on close
- transport failures (unreachable server, HTTP errors) come back as readable tool errors
- `headers` carries auth such as a bearer token; nothing logs them
- MCP tools are now marked `external`, so result_shaping caps and fences their results even when
  they are added to the registry directly instead of through `catalog=`

Tests run against a local stdlib HTTP server (`tests/fixtures/fake_mcp_http.py`). Not done:
the optional GET stream for server-initiated messages, OAuth discovery, resumable streams.

## Next

- An eval where tool descriptions matter (the model chooses between near-duplicate tools by
  description quality), to test tool-description rewriting.
- Small core toolset plus code mode for the rest (ideas log): compare a 150-tool catalog behind
  search against exposing the catalog as functions inside run_code.
