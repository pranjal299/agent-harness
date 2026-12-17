# Context round 6: where does the prompt cache break? (measurement, no new flag)

## What was added
`harness/cache.py`: `CacheSimulator.breaks` now attributes re-written tokens to the first request block that
changed (`tools`, `system`, `user`, `tool:<name>`, ...). Re-written means the new versions of blocks that sit
where the previous request had cached blocks, so they are paid at write price (125%) instead of read price
(10%). Appending new messages is not a break. Cost accounting is unchanged; this is diagnostics only.
`evals/cache_breaks.py` runs episodes and prints the breakdown. Tests: `CacheBreakAttributionTest` (2 new,
102 total pass).

## Results (full config, 8 seeds per family and profile)

| family | profile | cache-read share of input | re-written after a break, % of cache writes | where |
|---|---|---|---|---|
| longread | weak / mid / strong | 93 / 92 / 91% | 9 / 8 / 7% | old read_file results, cleared at 30k |
| benchreport | weak / mid / strong | 94 / 92 / 91% | 10 / 10 / 10% | old bash results, cleared at 30k |
| needle | all | 96% | 0% | no breaks |
| bugfix | all | 89% | 0% | no breaks |

- The tool list and the system prompt never broke the cache in any run, so the layout already meets the Manus
  rules (byte-stable prefix, no timestamps, deterministic JSON, tools not removed mid-run).
- About 90% of cache writes are genuinely new content (new tool results). The only breaks come from clearing
  or evicting old results, one or a few times per episode. Their cost is at most about 3 to 4% of episode cost,
  and clearing or eviction pays it back by shrinking every later request.
- The lower cache-hit ratio under episode_eviction (0.92 to 0.86 on longread) is a smaller denominator, not
  more breaks: writes stay the same (457k vs 452k tokens for 8 mid episodes) while reads fall by 45%.

## Recommendation
No change to the prompt layout is needed. Keep `evals/cache_breaks.py` as a regression check: a future change
that puts anything variable in the system prompt or tool list will show up as `system` or `tools` breaks.
