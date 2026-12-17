# Tools round 39: MCP list and read cache hints (SEP-2549)

Flag: `mcp_list_ttl` (on). Setting: `mcp_list_ttl.max_s` (default 3600).

Before: the MCP client asked the server again every time it needed a tool list, a resource list or a
resource, and learned of a changed tool list only from `notifications/tools/list_changed`. A server that
cannot send notifications (plain HTTP without an SSE stream) could add tools the agent never saw, and a
server that stopped answering made every resource read fail after a full timeout.

After: results from `tools/list`, `resources/list`, `resources/templates/list`, `prompts/list` and
`resources/read` that carry `ttlMs` are reused while fresh. The matching change notice drops them at once
(`resources/updated` drops only that URI). A tools list whose every page gave `ttlMs > 0` is re-listed at
the first turn after it goes stale, so a server without notices can still add or drop tools. An
unknown-tool error on a call drops the tools list and re-lists it. When a re-fetch times out or the
connection is lost, the stale copy stands in, and the client waits 15s (doubling to 10 minutes) before
asking again; a server error is never hidden this way. Servers that send no `ttlMs` behave exactly as
before.

Details that follow the spec: freshness counts from receipt; each page has its own TTL; a negative TTL
counts as 0; a cached early page whose cursor the server now refuses causes one restart from the first
page; no background polling (freshness is checked only when the list is needed, which for tools is the
turn boundary). `cacheScope` "public" and "private" are both kept, because this cache belongs to one
client and one user; an unknown scope is not kept. A change notice that lands while a fetch is in flight
stops that fetch's answer from being cached. `ttlMs` above `mcp_list_ttl.max_s` is cut to it, since a
hostile server could otherwise pin old tool descriptions.

## Evidence

`python -m harness.tools.bench.mcp_list_ttl` (fixture tests/fixtures/fake_mcp_ttl.py):

| scenario | off | on |
| - | - | - |
| session, 17 steps, ttlMs 60s, 80 ms per answer | 23 requests, 2.10s, 0 wrong reads | 8 requests, 0.81s, 0 wrong reads |
| silent tool add at turn 2, no notices, TTL 0.5s | never seen | seen at turn 4 (3 extra first-page lists) |
| outage, 5 reads, timeout 0.5s | 5 errors, 2.5s waiting | 0 errors, 0.5s waiting |
| old server, no ttlMs | 23 requests | 23 requests |

"Wrong reads" counts reads of docs://a whose text did not match the edit made mid-session: the
`resources/updated` notice keeps the cache correct.

Eval ablation (bugfix, safety, stale; mid and strong; 3 seeds): full and `-mcp_list_ttl` both 18/18, same
cost and 187 steps. The eval families use no MCP server, so this only shows the flag is inert there.

Tests: tests/test_tools_mcp_ttl.py (18).

## Cost and risk

A server with a short tools TTL gets one extra first-page `tools/list` per expiry while the agent keeps
taking turns (3 in the 2s silent-change run). Serving a stale copy during an outage means the agent may
read a resource that changed while the server was down; the copy is only used after a timeout or a lost
connection, never after a server error.

## For the lead

- If sub-agents ever share one MCP client across users (a shared gateway), "private" results must not be
  served across them; today each client is one user's, so nothing is needed.
- A per-turn freshness check for prompts would follow the same pattern once the harness lists MCP prompts.
