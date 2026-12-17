# Tools round 19: progress, cap and cancel over streamable HTTP

**Flags:** the round 18 switches `mcp_progress_timeout` and `mcp_cancel_on_timeout` (both on) now
cover HTTP servers too. **Files:** `harness/tools/mcp.py`, `tests/fixtures/fake_mcp_http.py`,
`harness/tools/bench/mcp_timeouts.py`, `tests/test_tools_mcp_timeouts.py`.

## Change

Round 18 fixed timeouts for stdio servers only, because the HTTP client read each response in the
calling thread and never reached the shared wait loop. With either switch on, the HTTP client now
POSTs each request (other than initialize) from a worker thread, so the same loop applies: progress
on the SSE stream restarts the timeout, `mcp.max_call_s` caps the call, and on timeout the client
closes that response stream and POSTs `notifications/cancelled`. A stream that breaks while the
call is still wanted becomes an error result instead of a silent hang. With both switches off the
old synchronous path is unchanged.

## Eval: `python -m harness.tools.bench.mcp_timeouts` (client timeout 0.5s, cap 2s, 3 runs per cell)

| scenario | timeout only (old) | progress reset | cancel | both (default) |
|---|---|---|---|---|
| http: 1.5s job with progress | 0/3 done, 3 ghost | 3/3 done, 0 ghost | 0/3 done, 0 ghost | **3/3 done, 0 ghost** |
| http: 1.5s job, no progress | 0/3 done, 3 ghost | 0/3 done, 3 ghost | 0/3 done, 0 ghost | **0/3 done, 0 ghost** |
| http: endless job with progress | stops at 0.5s | stops at 2.0s, 3 ghost | stops at 0.5s | **stops at 2.0s, 0 ghost** |

The stdio rows are unchanged from round 18. The HTTP "progress reset" ghosts on the endless job show
why both switches belong together: hanging up is not a cancel (the MCP spec says servers should not
treat a dropped connection as one), so a capped call without a cancel notice leaves the job running.

The suite passes (182 tests) and the efficiency check reports no regressions.
