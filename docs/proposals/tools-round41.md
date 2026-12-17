# Tools round 41: MCP Events, poll delivery (SEP-3415)

Flag: `mcp_events` (on). Module: `harness/tools/mcp_events.py`. Inert unless a loaded MCP server declares
`io.modelcontextprotocol/events` in `capabilities.extensions`, so no eval family changes.

## Why

An agent waiting on something outside it (CI, a deploy, an email) checks a status tool every turn. Each
check is a model turn. The Freehand paper in the ideas log found a fixed 30 s timeout caused 334 polls; the
same waste happens with status tools. SEP-3415 lets a server publish event types, and the client subscribes
once and reads only what happened.

## What it does

- `mcp_list_events`, `mcp_watch_event(server, name, arguments)`, `mcp_wait_events(timeout_s, names)`, all
  marked external, so result_shaping fences payloads.
- Every `events/poll` declares the client capability in `_meta`, as the extension requires.
- Poll cadence follows the server: again at once on `hasMore`, else `nextPollMs`, floor
  `mcp_events.min_poll_ms` (default 1000 ms, the spec's floor).
- Dedup by eventId per subscription (delivery is at least once).
- `truncated: true` gives a warning to re-read state with tools before trusting the list.
- A null response cursor is never persisted; a saved cursor resumes with `maxAgeMs`
  (`mcp_events.max_age_ms`, default 300000).
- -32023, -32024, -32026 and -32601 end the subscription with the reason; -32025 and lost connections
  back off.
- Between turns, due subscriptions are polled and a count-only note is added (no payload text).
  `mcp_events.poll_each_turn` turns this off.
- Caps per wait: 20 events, 2,000 characters of data each; waits capped at `mcp_events.max_wait_s` (60 s).
- Subscriptions, cursors, last 200 eventIds and queued events go into middleware state for resume.

## Evidence

Tests: `tests/test_tools_mcp_events.py`, 17 tests (fixture `tests/fixtures/fake_mcp_events.py`).
Full suite 426 OK; efficiency check shows no regressions.

Bench `PYTHONPATH=. python3 -m harness.tools.bench.mcp_events`:

```
CI wait (run finishes at 4 s; 0.5 s simulated model time per turn)
  off-no-pause  tool calls   8  server requests   8  saw result True  seen +0.01 s after it finished
  off-sleep2    tool calls   5  server requests   3  saw result True  seen +1.55 s after it finished
  on            tool calls   2  server requests   6  saw result True  seen +0.01 s after it finished
Projected for a 10-minute CI run, same turn costs (arithmetic, not measured): off-no-pause 1200 turns, off-sleep2 480 tool calls, on 11 tool calls (waits are capped at mcp_events.max_wait_s, default 60 s)
At-least-once delivery: plain client 7 duplicate(s); module 0 duplicates over 4 events
Buffer cut off (3 events, server keeps 1): plain client 1 event, warned False; module 1 event, warned True
```

The 4 s run is short so the bench stays fast; the 10-minute line is arithmetic from the same turn costs,
not a measurement. The win is in model turns, not server requests (the module polls the server a few
times per wait, which costs no model tokens).

Ablation (bugfix, safety, stale; mid and strong; 3 seeds): full 18/18, cost 0.5403, 187 steps;
`-mcp_events` identical. Expected, since no eval server offers events.

## For the lead

- An eval family with an outside wait (a fake CI server with and without the events extension) would
  measure the turn saving under a real agent loop. Suggested grading: success, model turns, cost.
- Push and webhook delivery are left out on purpose: push needs a long-lived stream, and webhooks need an
  inbound listener and the spec's signing checks. Poll covers the agent-waits case.
