# Context round 5: batched clearing (`batched_clearing`), tested and left off

## The idea
Every rewrite of an old message breaks the prompt cache from that message on, so the next request pays
cache-write price (125%) instead of cache-read price (10%) for everything after it. Anthropic's context
editing has `clear_at_least` for this: skip a clearing that frees too few tokens. The new flag
`batched_clearing` applies that to both tool-result clearing and episode eviction: a clearing or eviction
runs only when it frees at least `context.clear_at_least` tokens (default 4k). Clearing right before a
compaction is never skipped, because any clearing is cheaper than a summary.

Code: `_worth_it` in `harness/context/manager.py`; flag and param in `harness/context/flags.py`.
Tests: `BatchedClearingTest` (4 new, 100 total pass).

## Results (40 seeds per arm; raw: agent-harness-results/context-round5-results.json)

| family | profile | +episode_eviction cost | + batched @2k / 4k | + batched @8k |
|---|---|---|---|---|
| longread | weak / mid / strong | -19 / -20 / -20% | identical | same cost, weak success 62.5 -> 57.5 |
| needle | weak / mid / strong | -6 / -5 / -4% | identical | identical |
| benchreport | weak / mid / strong | -16 / -13 / -14% | identical | mid success 62.5 -> 60 |

Batched clearing on top of plain clearing (`+batched_clearing` vs `full`) is identical on all three families.

## Why it did nothing
The triggers already batch. Eviction runs only above 16k tokens of context, and each run clears many results
at once (a mid longread episode: 4 evictions clearing 31 results, about 8 per run), then context drops well
under the trigger. Plain clearing at 30k behaves the same way. So no clearing in these runs freed less than
4k, and an 8k floor only delays clearing, which costs a little accuracy on the weak profile.

## Recommendation
Leave `batched_clearing` off. Revisit it only if a trigger is set low (a few thousand tokens), where clearing
would fire every turn. The cache-hit drop under eviction (0.92 to 0.86 on longread) is the price of the
evictions themselves, and the 13 to 20% cost saving already accounts for it.
