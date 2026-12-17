# Context round 10: shared identifiers must not count as a "use"

Branch ws/context. 40 seeds per arm, deltas against `full` with 95% bootstrap intervals.
Raw numbers: agent-harness-results/context-round10-results.json.

## The risk

Round 9's `evict_requires_use` evicts a read once a later action carries one of the read's identifiers. In a real repo
many files share identifiers: a header naming the same config file, a ticket number, a version string. A note about one
file that mentions such a token then counts as using every file, which is the plain rule again.

## The fix: new param `context.evict_common_min` (default 4)

Identifiers found in 4 or more distinct uncleared tool results are treated as boilerplate and ignored. A result whose
identifiers are all boilerplate needs its own path in a later action to count as used. 0 turns the filter off.

## New eval: `benchreport_bp`

The same task as benchreport, but each of the 24 docs carries one shared header line
(`Applies to config/tuning.txt (owner=perf_team, rev=v2.3, ticket=PERF-1182)`) and the oracle labels each note with
`config/tuning.txt: `. This is built to show the failure, so its numbers show the mechanism, not a real-world rate.

| benchreport_bp success | weak | mid | strong |
|---|---|---|---|
| full | 2.5 | 35.0 | 77.5 |
| +episode_eviction, plain rule | 0.0 | 45.0 | 82.5 |
| +episode_eviction, use, filter off | 0.0 | 45.0 | 82.5 |
| +episode_eviction, use, filter on (default) | **75.0** [+57,+85] | **97.5** [+48,+78] | **100** [+10,+35] |

Cost is -17 to -19% vs full with the filter on, the same as without it. Without the filter, `use` falls back to exactly
the plain rule here.

On benchreport, longread and needle the filter changes nothing: same success, cost within 1 point.

## Limits

- An identifier shared by 2 or 3 results still counts as a use. Lowering the threshold to 2 would also drop real
  matches between a file and its own copy, so it stays at 4 until a real-model run (C1 in live-runs-queue.md) shows
  how often this happens.
- The rest of round 9's caveats stand.

## Proposal

Keep `evict_common_min` at 4 alongside `evict_requires_use`. It is part of the eviction recommendation in
context-round9.md and needs no core change.
