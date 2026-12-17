# Tools round 20: MCP resources as two read-only tools

**Flag:** `mcp_resources` (default **on**; adds tools only when a loaded server declares the
resources capability). **Files:** `harness/tools/mcp_resources.py`, `harness/tools/mcp.py`
(list_resources, read_resource), fake server resources in `tests/fixtures/`,
`harness/tools/bench/mcp_resources.py`, `tests/test_tools_mcp_resources.py`.

## Problem

MCP servers publish data two ways: tools, and resources addressed by URI (schemas, docs, files,
records). The harness used only tools, so anything a server published as a resource, and every
`resource_link` a tool returned, was out of the agent's reach.

## Change

When at least one loaded server offers resources, the agent gets `mcp_list_resources` (resources and
URI templates, paged per server with a cursor) and `mcp_read_resource` (text as text, binary as a
one-line note). Both are read-only, so the effect ledger leaves them alone, and marked external, so
result shaping caps and fences what they return like other third-party output. With several servers,
a read names the server, or uses the server a URI was listed under. Reads use the round 18 progress
and cancel handling.

## Eval: `python -m harness.tools.bench.mcp_resources`

| config | answer reachable (answer only in a resource) | schema tokens per request |
|---|---|---|
| mcp_resources on | yes | 168 |
| mcp_resources off | no | 0 |
| on, server without resources | n/a | 0 (no tools added) |

This is a capability, not a measured gain: the simulated suite has no task whose answer lives in a
resource, so the bench shows reach and cost only. The cost is paid only by agents whose servers
publish resources, which is why the flag is on by default. A live-model task family with resource
answers would measure the gain; that belongs to ws/evals.

The suite passes apart from the two known preset tests (see tools-rounds16-19-for-lead.md), and the
efficiency check reports no regressions.
