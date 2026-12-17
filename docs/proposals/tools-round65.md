# Tools round 65: the harness retries temporary tool failures (`tool_transient_retry`)

## Before / after

Before: when an MCP tool or a broker http tool failed with a rate limit, a 503, "temporarily unavailable" or a
connection reset, the model saw the error and decided what to do. Model retries were only for model API errors
(retry_backoff); tool errors went straight back.

After: for external tools (MCP and broker tools, plus names in `tool_transient_retry.tools`):

- A temporary failure on a tool that is safe to send twice (read-only; idempotent from a trusted server) is sent
  again by the harness, up to 2 times, waiting 1 s then 2 s, or the "retry after N" the error gives, while the
  total wait stays under 8 s (`tool_transient_retry.max`, `.base_s`, `.max_wait_s`). A success carries one line
  outside the fence: "shop__price failed temporarily and succeeded after 1 retry by the harness (1 s waited)."
- A temporary failure on a tool that may change things is never resent. The error gets one line naming the call:
  "If it did not take effect, call shop__post({"line": "hello"}) again."
- When retries run out, or the service asks for a longer wait than 8 s, the error says so and names the call to
  make later.
- Timeouts are not retried unless `tool_transient_retry.timeouts` is set; messages that already say a call may
  or may not have happened (round 62) are left alone. The broker returns 429/5xx as an ordinary result, so its
  status line counts as a failure.

Why: "Retry, Repeat or Quit" (arXiv 2612.08648, ideas log): with one injected "temporarily unavailable" failure,
15 models retried 22.4% of outages and stopped on 65.9%; several never retried. Its first recommendation is that
the harness retry outages itself. arXiv 2609.35381 (ideas log): error advice that names the call to make works
far better than "wait" (88% vs 6% on rate limits). arXiv 2608.02645: retrying a write after an error can repeat
an effect that already happened, so writes are not resent.

## Evidence (python -m harness.tools.bench.transient_retry --episodes 200)

200 tasks against a real stdio MCP server loaded through mcp_config: 2–3 read-only lookups and, in half the
tasks, one post. Each call has a 35% chance of an outage (1, 2 or 3 failures; 60/30/10); a failed post wrote
its line anyway half the time. Three model habits after an error, three harness arms:

| model habit | arm | tasks done | of 146 with an outage | repeated posts | missing posts | sim s |
|---|---|---|---|---|---|---|
| gives up | off | 55 | 1 | 0 | 59 | 0.15 |
| gives up | on | 146 | 92 | 0 | 26 | 1.54 |
| gives up | resend everything | 160 | 106 | 30 | 8 | 2.09 |
| retries once | off | 115 | 61 | 19 | 28 | 0.22 |
| retries once | on | 167 | 113 | 25 | 8 | 1.74 |
| retries once | resend everything | 175 | 121 | 35 | 0 | 2.21 |
| retries 22.4% | off | 70 | 16 | 6 | 52 | 0.16 |
| retries 22.4% | on | 151 | 97 | 8 | 22 | 1.57 |
| retries 22.4% | resend everything | 165 | 111 | 31 | 5 | 2.13 |

The harness adds no repeated posts of its own: with a model that gives up, 0 with the flag on against 30 when the
harness resends every call. With the other habits the count rises slightly because those models now reach more
posts and repeat them themselves. The remaining failures are mostly failed posts (left to the model by design)
and outages lasting 3 failures (2 retries). Cost: about 1.4 s of waiting per task on the eval clock, and 0.5
to 0.7 more turns where tasks now get further.

Scripted ablation (bugfix, safety, stale, tools_catalog, needle, longread; mid and strong; 3 seeds): full and
-tool_transient_retry both 35/36, cost 4.6452, 703 steps (no tool outages there). Efficiency check unchanged.
Suite 705 OK.

## Limits

- Model habits are simulated from the paper's rates; a real-model run waits on an API key and Pranjal's yes.
- Writes that fail stay the model's call. Verify-before-retry (check the effect, then resend) would need a
  per-tool read-back and is a candidate for a later round.
