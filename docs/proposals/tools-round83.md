# Tools round 83: MCP results that are errors without the error flag (mcp_unflagged_errors)

## Problem

Microsoft Research's audit of 1,470 MCP servers (ideas log, 12-18) found that about 59% of results that
carried an error did not set `isError`. Our MCP client took `isError` at its word, so such a result went on as
a success. Everything downstream that acts on errors missed it:

- harness-owned retry (`tool_transient_retry`, round 65) never retried an unflagged 503 or rate limit
- the effect ledger (`effect_ledger`) recorded a failed write as **confirmed**, so a later resend would be
  refused as a duplicate even though nothing happened
- error classes, receipts and denial counts called it a success

Measured on the flaky fake server with failures sent unflagged, one `post` that failed and wrote nothing:

| | ledger | error counts | the model sees |
|---|---|---|---|
| flag off | requested, **confirmed**, finished | none | the 503 text as a normal result |
| flag on | requested, failed | 1 provider_error | the error, one line saying why, "did not send it again" |

A read-only call that failed unflagged once: flag off returns the 503 text; flag on retries and returns the
price ("succeeded after 1 retry").

## Design (harness/tools/mcp_unflagged.py, hooked in MCPClient._call_tool)

When `isError` is false, the result is checked against narrow shapes (structuredContent first, then the text):

- JSON body with a non-empty `error` / `errors` and no data alongside (`data`, `result(s)`, `items`, ...),
  `success: false` or `ok: false` with a message, `status: "error"/"failed"` with a message, or an HTTP error
  code (400 to 599) in `status`/`statusCode`/`code` with a message
- short text (400 characters or fewer) starting like an error (`Error:`, `ERROR`, `SomeError:`, `Failed to`,
  `Traceback (most recent`, `HTTP 503`, `404 Not Found`, `Request failed with status code 401`), a whole
  message like `Unauthorized` or `Forbidden`, or a transport failure in the first words (`ECONNREFUSED`,
  `connection reset`, `rate limit exceeded`, `too many requests`, not followed by "errors")

A match turns the result into an error (fenced like any server error under `mcp_error_fence`) with one line
saying the server returned it as a normal result and why it is treated as an error. Options:
`mcp_unflagged_errors.mode` = `note` only adds the line; `mcp_unflagged_errors.servers` limits it to named
servers. Counter `unflagged_errors` on the client.

## Bench (harness/tools/bench/unflagged_errors.py)

Two labelled sets of result texts, written to the shapes common servers return. I tuned the patterns on the
first and wrote the second afterwards, without changing the patterns after scoring it.

| set | errors caught | good results wrongly called errors | precision | recall |
|---|---|---|---|---|
| tuning (40 + 40) | 39 / 40 | 0 / 40 | 1.00 | 0.975 |
| held out (20 + 20) | 16 / 20 | 0 / 20 | 1.00 | 0.80 |

Held-out misses: a SOAP-style `{"fault": {...}}`, `Bad Request: ...`, "The requested resource could not be
found.", "Unable to complete the request: upstream returned 502". These stay results; precision was the goal,
because a false error throws away a working answer. The good results include log searches, docs about error
handling, `{"error": null, "data": ...}`, `{"errors": []}`, counters and issue titles with "Error 500".

The corpora are hand-written, not sampled from real servers; a real-server sample would be the better test
once MCP traffic logs exist.

## Evals

All 18 families, weak/mid/strong x 3 seeds, `full` vs `-mcp_unflagged_errors`: both 138/162, cost 25.272, 3613
steps, identical. No eval family has an MCP server that returns unflagged errors, so the check never fired
(0 hits): it costs nothing on ordinary work, and the gain shows in the tests and the ledger table above.
Suite: 910 tests OK. Efficiency check: no regressions.

## For the lead

1. The evals have no family with external tools that fail without saying so. A small family (an MCP server
   that returns an unflagged 503 on the first read and an unflagged failure on a write, where success needs a
   retry and an honest "it didn't post") would measure this and round 65/66 retry together.
2. The credential broker's http tools (round 47) already map HTTP status to errors; nothing to change there.
