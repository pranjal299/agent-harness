# Tools round 18: MCP progress-aware timeouts and cancellation

**Flags:** `mcp_progress_timeout` (on), `mcp_cancel_on_timeout` (on). Parameter `mcp.max_call_s`
(default 300; per server `maxCallSeconds`). **Files:** `harness/tools/mcp.py`, `harness/tools/mcp_config.py`,
`harness/tools/bench/mcp_timeouts.py`, `tests/fixtures/fake_mcp_slow.py`, `tests/test_tools_mcp_timeouts.py`.

## Problem

The MCP client gave every call a fixed timeout (30s) and then simply stopped waiting. Two things
went wrong:

1. A long job that reports progress (a build, a crawl, a migration) was cut off at 30s even though
   the server was plainly still working. The MCP spec lets a client pass a `progressToken` and says
   clients may restart the timeout on progress, with a hard maximum.
2. After the timeout the agent was told the call failed, but the server kept going and finished the
   work anyway: a "ghost" side effect. The agent then retries and the effect happens twice. The spec
   says to send `notifications/cancelled` for a request the client gives up on.

## Change

`tools/call` now sends a `progressToken`. Each `notifications/progress` restarts the timeout, up to
`mcp.max_call_s` in all. On timeout the client sends `notifications/cancelled` with the request id,
drops any late reply, and tells the model how far the job had got ("last progress 7 of 15; asked the
server to cancel it"). The client stays usable afterwards.

## Eval: `python -m harness.tools.bench.mcp_timeouts`

Slow fake server, client timeout 0.5s, cap 2s, 3 runs per cell. "ghost" means the server finished
the work after the agent was told the call had failed.

| scenario | timeout only (old) | progress reset | cancel | both (new default) |
|---|---|---|---|---|
| 1.5s job with progress | 0/3 done, 3 ghost | 3/3 done, 0 ghost | 0/3 done, 0 ghost | **3/3 done, 0 ghost** |
| 1.5s job, no progress | 0/3 done, 3 ghost | 0/3 done, 3 ghost | 0/3 done, 0 ghost | **0/3 done, 0 ghost** |
| endless job with progress | stops at 0.5s | stops at cap 2.0s | stops at 0.5s | **stops at cap 2.0s** |

Each switch fixes its own failure and both together fix both. The cap keeps a server that reports
progress forever from holding a turn open. The round 12 effect ledger guards against repeats after
a crash; cancellation closes the other path to a double effect, a timeout followed by a retry.

The suite passes (178 tests) and the efficiency check reports no regressions.

## Limits

- Over streamable HTTP, progress on the response stream already keeps the socket read alive, but the
  total cap and the cancel notice apply only to stdio servers for now (the HTTP client blocks in one
  read per call). A next step for HTTP is to run the POST in a worker thread so the same wait loop applies.
- A server is free to ignore a cancel; the bench server honours it.
