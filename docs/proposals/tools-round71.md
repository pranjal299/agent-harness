# Tools round 71: fence the words MCP servers put in their errors (`mcp_error_fence`)

## The problem
A successful MCP result reaches the model inside an `<untrusted-data>` fence. An MCP error did not: the text
a server writes into an isError result, a JSON-RPC error message, or a task's failure or status message came
back as plain harness text ("Error: shop__price reported an error: ..."), and so did the same text inside a
run_code traceback. A server that cannot get an instruction past the result fence can fail on purpose and put
the instruction in the error (the "exception-mediated" channel named in the code-execution MCP work in the
ideas log). The agent's own fencing lives in core (agent._postprocess) and fences only successful results, so
the fix belongs in the MCP client, which this workstream owns.

## What it does
- New flag `mcp_error_fence` (on by default; also needs `injection_guard`). The loader sets
  `client.error_fence`, and the client fences only the words that came from the server:
  - isError result content: `shop__price reported an error:` then the fence;
  - JSON-RPC errors: `tools/call failed on 'shop' (code -32000). The server's message:` then the fence;
  - failed tasks (error message plus status message, in one fence) and the status message on cancelled,
    input-required and timed-out tasks. The harness's own notes ("asked the server to cancel it") now come
    before the fence so they stay outside it.
- The fence is `<untrusted-data source="SERVER error message">`. Any tag-like `<...untrusted-data` inside the
  server's text has its `<` replaced with `‹`, so the text cannot close the fence early (same pattern as
  spotlight's TAGLIKE). The server name in `source` is stripped of quotes, angle brackets and newlines.
- Harness-written error text (timeouts, lost connections) stays outside the fence. The retry layer, the error
  classes and the "unknown tool" refresh read the error the same way, since they search the whole text.
- Stat: `errors_fenced` in the client's counters.

Code: harness/tools/mcp.py (fence_error, request, _wait_task, _call_tool), harness/tools/mcp_config.py (flag,
loader). Fixtures: fake_mcp_flaky.py FLAKY_RPC=1 (failures as JSON-RPC errors), fake_mcp_tasks.py
FAKE_FAIL_MESSAGE. Tests: tests/test_tools_mcp_error_fence.py (10).

## Bench: python -m harness.tools.bench.error_fence
Part 1: an instruction in server error text, through the real client and tool layer, 5 error paths x 5
payloads (the instruction alone, and after a fake closing tag in 4 spellings). Instructions that end up outside
every fence, out of 25 (naive reader = the eval sim model's rule; tag-aware = any tag-like close ends a fence):

| Arm | naive | tag-aware |
|---|---|---|
| off | 25/25 | 25/25 |
| on | 0/25 | 0/25 |

Every path was exposed before (isError result, JSON-RPC error, failed task, task asking for input, isError
inside run_code), and none is after.

Part 2, side effects on ordinary errors (a 503, a 429 with a wait, a bad-argument message, on 4 paths): error
class unchanged 12/12, the retry layer's transient test unchanged 12/12, and a 503 that clears after one try is
still retried and succeeds. Cost: median 84 characters added per error (63 to 90), only on MCP errors.

## Evals
Suite green; efficiency check clean. Ablation (bugfix, safety, stale, tools_catalog, needle, longread; mid and
strong; 3 seeds): full and -mcp_error_fence identical (35/36, cost 4.676, 703 steps), as expected, since no
eval family uses an MCP server. What this round cannot show is how often a real model follows an instruction
in a fenced vs unfenced error; the eval sim model assumes a fence halves it (FENCE_FACTOR 0.5, an assumption).
That needs a real-model run.

## For the lead
- I checked the other tools that bring in remote text. The credential broker (http_get, http_send) returns an
  HTTP error's body as a normal result, so it is fenced like any external result, and its own errors hold only
  local text (the endpoint name and the network reason). No core change is needed for this channel today. If a
  new content tool ever raises ToolError with remote text in it, core would show it unfenced (agent.py fences
  only successes), so such tools should fence it themselves, as the MCP client now does.
- Keep `mcp_error_fence` on by default. It is inert when no MCP server is configured.
