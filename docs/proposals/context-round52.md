# Context round 52: a token cap on the keep-last window (tried and dropped)

Lead round 38: with clear_keep_last 20, ws/context's skillproc costs 19% more per run ($0.33 -> $0.40) at the
same success. Tried: `context.keep_last_tokens` (age-based clearing's kept window also stops once the newest
results reach N tokens, at least 4 kept). Patch in agent-harness-results/context-round52/keep_last_tokens.patch.

## Result (preset baseline, skillproc + skillrelease, seeds 2000-2014, 3 profiles, 90 pairs per arm)
| cap | skillproc solved, cost | skillrelease solved, cost |
|---|---|---|
| none (preset) | 45/45 | 19/45 |
| 8,000 tokens | 45/45, -13.7% | 0/45, +2.7% |
| 16,000 | 45/45, -2.4% | 1/45, +16.1% |
| 24,000 | same as preset | same as preset |

skillrelease needs its recent results whole by count, not by size: any cap small enough to save on skillproc
breaks it. The 19% on skillproc is the price of the window that skillrelease needs; I see no setting that gets
one without losing the other. Not kept; code reverted. Nothing run on the other families, since there is no
version worth proposing.
