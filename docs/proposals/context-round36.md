# Context round 36: work redone after a compaction

Lead's round 13 pick (AutoCompact, arXiv 2610.02163: summaries checked for missing key state and missing next
action). A summary that loses state shows up as re-reading what was already read; one that loses the plan shows
up as steps before the next new action.

## Probe
`agent-harness-results/context-round36/redo.py`: one compaction forced at 50% of the reference run; after it,
`redo` counts read_file calls on paths read successfully before it, and `lag` the steps until the first call that
is not such a re-read. longread, needle, rulekeep; held-out seeds 100-129; 3 profiles (270 forced runs per config).
The round 34 SimModel fix is applied so cached_compaction is measured fairly.

| config | success never / forced | re-reads per run | steps to first new action | extra cost of the compaction |
|---|---|---|---|---|
| recommended (read list on) | 98% / 94% | 0.23 | 0.05 | +$0.010 |
| recommended without the read list | 98% / 90% | 0.77 | 0.05 | +$0.016 |
| +rule_compaction | 98% / 97% | 0.11 | 0.05 | +$0.017 |
| +observational_memory | 98% / 93% | 0.24 | 0.05 | +$0.002 |
| +cached_compaction | 98% / 94% | 0.23 | 0.05 | -$0.004 |

## What it shows
- No variant loses the next action in the sim (0.05 steps): the oracle's plan lives in its notes and todo list,
  which every variant carries. A real-model check would need the summary itself to hold the plan.
- Missing state is what costs: without the read list a third of the forced runs re-read a file, and success drops
  4 points more. The read list (on since round 10) removes most of it.
- Compaction by rule re-reads least and keeps the most tasks, as in round 27 (+4.4 on seeds 200-239). It is off
  because natural compaction tied; the preset now rarely compacts in the sim at all (round 34), so the forced
  probe is the only evidence either way. Worth the live run C6.
- cached_compaction matches the summary it replaces on state and is the only variant whose compaction costs
  less than nothing extra here.

No code change this round.
