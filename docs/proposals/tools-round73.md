# Tools round 73: a circuit breaker per MCP server (`mcp_circuit_breaker`)

## The problem
Round 65's harness retry resends a call that fails temporarily (rate limit, 5xx, connection errors), with
backoff. That is the right unit for a blip and the wrong one for an outage: every model call to a server that is
down still costs up to three sends and a few seconds of backoff, and the model, told the call "failed
temporarily", tends to try the next call to the same server, and the next. The ideas log has an OpenClaw
incident where a sustained 429 led to 500+ re-sends of one message (the fix there was typed error handling plus
a circuit breaker), and arXiv 2612.08648 measures re-issue rates for failing calls of 0 to 70% by model family.
A down server gets hammered, a rate-limited one stays rate-limited longer, and the agent's time goes to waiting.

## What it does
Middleware breaker.py, flag `mcp_circuit_breaker` (on by default; nothing changes until a server fails three
model calls in a row). It wraps the fn of every MCP tool outside the retry wrapper, so it counts model calls,
not resends, and it also works inside run_code. Per server it counts the model calls in a row that ended in a
temporary failure after any retry (the retry layer's own test, plus the server process exiting, a lost
connection or a timeout). At `mcp_circuit_breaker.failures` (3) the breaker opens: for `cooldown_s` (30 s on the
agent's clock) every call to any tool of that server is answered at once without reaching it:

    [harness] shop is not taking calls: its last 3 calls failed with temporary errors (503). The harness is
    holding calls to shop for 30 s more, so shop__price was not sent.
    Do the work that does not need shop first, then call it again; if the work cannot go on without it,
    finish and say what could not be done.

After the cool-down the next call goes through as a single probe. Success, or an error that is not temporary
(bad arguments, not found, sign-in), closes the breaker; a failed probe reopens it for twice as long, up to
`max_cooldown_s` (300 s). A held call never reached the server, so holding a write is safe. errors.classify
reads the note as provider_error, the same class as the outage itself. Stats: breaker_opened, breaker_held,
breaker_probes, breaker_closed; the failure counts survive a checkpoint, the clock readings do not.

## Evidence
Bench `python -m harness.tools.bench.circuit_breaker`, no real model. A task of 20 items, 10 needing a price
from MCP server `shop` and 10 needing only a local tool; shop returns 503 for the first D simulated seconds;
each model turn costs 6 s and retry backoff runs on the same clock. Two fixed policies after a failed shop call:
`defer` (move the item to the end, give it up after 4 tries) and `hammer` (resend at once, up to 8 tries per
item; a held call is deferred like `defer`).

| outage | policy | breaker | requests to the down server | model turns | sim seconds | items done |
|---|---|---|---|---|---|---|
| none | both | off / on | 0 / 0 | 21 / 21 | 127 / 127 | 20 / 20 |
| 30 s | defer | off / on | 6 / 6 | 23 / 23 | 145 / 145 | 20 / 20 |
| 30 s | hammer | off / on | 9 / 9 | 24 / 26 | 154 / 166 | 20 / 20 |
| 120 s | defer | off / on | 24 / 12 | 29 / 31 | 199 / 200 | 20 / 20 |
| 120 s | hammer | off / on | 36 / 12 | 32 / 32 | 230 / 206 | 19 / 20 |
| 600 s | defer | off / on | 126 / 18 | 53 / 52 | 447 / 333 | 10 / 10 |
| 600 s | hammer | off / on | 183 / 21 | 75 / 93 | 637 / 584 | 13 / 10 |

- Requests reaching a down server fall by half at 120 s and by 86 to 89% at 600 s. With no outage, and with
  a 30 s outage, the run is unchanged except one case (30 s hammer, +2 turns, +12 s: held items wait for the
  probe instead of landing on the first good resend).
- The cost: a held call is answered at once, so a model that gives an item a fixed number of tries uses them up
  faster in clock time. In the 600 s hammer run, the run without the breaker spent so long in backoff that the
  server came back while it still had tries left (13 items), and with the breaker it gave three of them up
  sooner (10). At 120 s the same effect went the other way (19 vs 20). The note tells the model how long the
  hold lasts and to finish other work first; a policy that read it would not lose items, but this bench's fixed
  policies do not read it, and only a real-model run can say what models do.
- Tests: tests/test_tools_breaker.py, 8 tests against the real stdio fake server (opens after 3 and holds every
  tool of the server; probe closes on success; failed probe doubles the cool-down; lasting errors never open it;
  a success resets the count; held inside run_code; flag off; settings).
- Suite and efficiency check clean; ablation full vs -mcp_circuit_breaker identical (35/36, cost 4.676, 703
  steps), since no eval family uses MCP.

## For the lead
No core change. The default thresholds are a judgment: 3 failures and 30 s keep short blips (the 30 s rows) at
no cost. A real-model run on an outage task is the check that matters for the items-done trade-off above; it
needs an API key and Pranjal's yes for that run.
