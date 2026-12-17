# Tools round 10: MCP tool annotations need a trusted server

**Status:** built on ws/tools. New flag `mcp_annotations_need_trust` (default **on**). Config key `"trusted": true` per server.

## Why
MCP tools can carry annotations such as `readOnlyHint`. This harness acts on that hint in two places:
- the agent runs a batch of calls in parallel only when every call is read-only,
- result_shaping's auto_concise (round 2) re-runs an over-cap read-only tool in concise form, so the tool is called twice.

A server that marks a write tool read-only (by mistake or on purpose) would therefore get its writes run concurrently, or run twice. The MCP spec is explicit: "clients MUST consider tool annotations to be untrusted unless they come from trusted servers" (Tools page, 2026-07-28 revision, checked today).

## What changed
`mcp_config.load` now believes annotations only from servers marked `"trusted": true`. For any other server, a tool that claims read-only gets `read_only = False` and `claimed_read_only = True`, so it runs one call at a time and is truncated rather than re-run when over the output cap (the existing test `test_write_tools_are_truncated_not_rerun` covers that path). New test: `test_annotations_only_believed_from_trusted_servers`.

## Cost
No eval family uses MCP servers, so no eval number moves. The cost of the safe default is lost parallelism and lost auto-concise on untrusted read-only MCP tools. Round 3 found parallel batches rarely matter in this suite, and an operator who trusts a server can mark it trusted in one line. The spec's MUST settles the default.

## Noted for later
The 2026-07-28 spec revision adds `resultType` (including `input_required` for multi-round requests), required `_meta` fields on requests, and `x-mcp-header` rules for HTTP. Our client speaks 2025-06-18, which servers still negotiate. Supporting the new revision would be its own round once servers using it appear.
