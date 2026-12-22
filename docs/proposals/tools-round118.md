# Tools round 118: keep a write whose outcome is unknown from being sent twice

From the ideas log part 5: SafeRetry-Bench (arXiv 2612.22975) found unsafe retries after unknown-outcome failures
in 13 to 27% of runs on three of six model setups even with a prompt rule, 0% with a scripted read-compare-retry
policy; when a tool offered an optional idempotency key, 110 of 111 misuses were the key added only on the retry,
so the harness should attach it from the first write. Our effect ledger (round 7) refuses an exact repeat of a write
that succeeded but lets any failed write be retried, and a timeout can come after the server acted.

## What it does (harness/tools/retrysafe.py, new flag retry_safety, default on)
On writes to outside services (the ledger's guarded tools):
- Request keys: when the write tool's schema has an optional key parameter (idempotency_key, idempotencyKey,
  client_token, clientToken, client_request_id, request_id, requestId, dedupe_key, dedup_key) and the model left
  it out, the harness fills it with a key from the tool name and the other arguments, so the first send and any
  retry with the same arguments carry the same key. A key the model set is kept. Same arguments, same key, which
  matches the ledger's rule that an exact repeat of a success is not resent.
- Hold after an unknown outcome: when such a write fails with a timeout, reset or closed connection, broken pipe,
  no response or 502/503/504, and the tool takes no key, the next identical call is held once with a note to read
  the service's state first. A read-only call to the same service in between lifts the hold; an identical call
  after the note is sent. Errors that say the request never left (connection refused, DNS, "not sent", 4xx,
  validation, initialize timeouts) hold nothing.
Stats retry_safety_keyed, retry_safety_unknown, retry_safety_held; state survives a resume.

## Evals (harness/tools/bench/retry_safety.py)
Simulated billing service; the first write fails in one of six ways (commit then timeout, timeout before commit,
502 after commit, reset before commit, connection refused, 400 invalid). Services with a key parameter drop a
repeated key. Simulated agent retries a failed write up to twice; when told to read state, lists records and stops
if its record is there.

| set | scenarios | duplicate records off -> on | missed -> | needless holds -> | write calls -> |
|---|---|---|---|---|---|
| dev (key: idempotency_key or none) | 12 | 4 -> 0 | 0 -> 0 | 0 -> 0 | 26 -> 24 |
| held-out, run once (clientToken, requestId, dedupe_key or none; other error wordings) | 24 | 8 -> 0 | 0 -> 0 | 0 -> 0 | 52 -> 50 |

An agent that ignores the note and retries anyway still makes 2 duplicates per set (the key-less tools: the hold
delays one retry only); request keys stop the duplicates whatever the agent does.

## Checks
Suite OK (1,105 tests, 1 skipped) after one change: tests/test_tools_taint.py ScopedApprovalTest, which already turns
off the effect ledger to test approvals alone, now also turns off retry_safety (its "failed call keeps its yes" case
retries right after a timeout). Efficiency: no regressions. 18-family ablation full vs -retry_safety identical
(138/162, 25.273, 3613 steps; 0 keys, 0 holds: no family has a flaky write). tools_catalog 6 seeds identical.

## Limits
- The key is filled only when the tool declares such a parameter; most MCP servers do not.
- The hold is one note: a model that ignores it and resends without reading still duplicates.
- Error classification is by wording; a server that reports a post-commit failure as a 4xx or in other words is
  treated as known-not-sent.
