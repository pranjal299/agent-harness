# Tools round 13: MCP tool lists that change mid-session

The MCP client ignored `notifications/tools/list_changed` (2025-06-18 spec, which our client
speaks). Servers use it when tools appear after a sign-in or an "unlock", or when a tool is
retired. Before this round, a tool added mid-session was unknown to the agent ("Unknown
tool"), a removed tool stayed listed until called, and a reworded description never reached
the model.

## The switch: `mcp_list_changed` (harness/tools/mcp_config.py, on by default)

- The client sets an event when the notice arrives (mcp.py).
- Middleware `McpToolRefresh` re-lists that server right after the tool call that caused it
  (servers send the notice just before the reply) and again before each turn:
  - new tools go through the same steps as at load time (`prepare_tool`, factored out of
    `load`): untrusted servers' readOnlyHint ignored, description lint, name and description
    sanitizing, poisoned-description handling;
  - removed tools leave the registry (and the loaded set);
  - changed descriptions or schemas are updated in place, under the same local name;
  - the model gets one line in that turn's tool result: which tools were added, removed or
    updated, and to use search_tools when the catalog is deferred.
- A failed re-list keeps the earlier tools and says so.
- New tools keep the catalog's deferral, so with a deferred catalog the request's tool list,
  and the prompt cache, are unchanged; the new tools show up in search_tools (the round 7 index
  fix keys the search index by the deferred tool names, so it rebuilds).
- The effect ledger (round 12) now also wraps tools that appear later.

## Evidence

This is a protocol gap, not a tuning choice, so the evidence is behavioural tests against a
fake stdio server that adds a tool, drops one and rewords one when "unlock" is called
(tests/test_tools_mcp_refresh.py):

- switch on: the new tool is announced and the next call to it works (4 x 3 = 12), the removed
  tool is gone, the description is updated, and the new tool is not trusted as read-only;
- deferred catalog: the new tool is deferred and search_tools finds it;
- switch off: the model's call to the new tool fails with "Unknown tool".

No simulated family uses MCP, so the agent evals and the efficiency check are unchanged
(check passes; crash bench identical).

## Limits

- Over HTTP, notices arrive only inside a request's SSE stream; the client does not open the
  standalone GET stream for server-initiated messages yet.
- Resource and prompt list_changed notices are still ignored (the harness uses tools only).
