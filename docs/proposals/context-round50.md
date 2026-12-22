# Context round 50: a digest of evicted results (not kept)

Lead round 35 candidate (Microsoft, arXiv 2606.10209: keep the last 5 tool pairs plus a one-message summary of
the 3 most recently evicted). Built without a model call: `context.evict_digest` made the eviction placeholder
list the key=value tokens the evicted result held (e.g. OWNER-3=kx63vv), capped at 240 characters, marked as
data copied from the output. Patch kept in agent-harness-results/context-round50/evict_digest.patch.

## Result (preset baseline, all 24 families, 3 profiles, seeds 1800-1804, 360 pairs)
Solved 310 -> 308, W/L 0/2, cost +1.1% (needle, needle_crash, plangoal, benchreport_bp +2.4 to 2.6%), per solved
task $0.1754 -> $0.1785. No family improved.

## Why
- The preset already keeps what an evicted result was used for: the agent notes facts (notes_memory), results that
  later actions keep using stay (evict_keep_reused), and loaded skills stay. A digest repeats values the agent
  already holds, and every repeated token is read again on each later turn.
- It also keeps values that later results superseded. Both losses ended done_wrong (rulekeep seed 1804 weak,
  heldvalue seed 1801 mid): those families change a value mid-task, and an evicted result's old value stayed in
  context beside the new one. The Microsoft workflow had no notes and no superseded values.

## Decision
Not kept; the code is reverted (as with reread_pin in round 40). No held-out run: there is nothing to propose.
A model-written summary of evictions would cost a call each time and has the same superseded-value problem.
