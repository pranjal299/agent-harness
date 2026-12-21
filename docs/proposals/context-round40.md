# Context round 40: compaction livelock (does our harness loop?)

Lead's round 25 pick (arXiv 2612.29384: a summary drops a file the agent needs, the re-read brings on the next
compaction; all 6 harnesses tested looped). Probe: `agent-harness-results/context-round40/r40_probe.py`, longread
and needle, seeds 0-9, 3 profiles (30 runs per cell), compaction trigger lowered to 0.15 so compaction fires.

| config | longread solved | compactions per run (max) | out of steps |
|---|---|---|---|
| recommended, trigger 0.15 | 27/30 | 0.1 (1) | 0 |
| without notes, trigger 0.15 | 0/30 | 0.7 (2) | 9 |
| without notes or read list, trigger 0.15 | 0/30 | 0.7 (2) | 13 |
| without notes, default trigger | 0/30 | 0 (0) | 7 |

needle: 30/30 with the preset; 18/30 without notes at trigger 0.15, 24/30 at the default trigger, no compactions.

## What it shows
- No livelock: never more than 2 compactions in a run. read_window (100-line reads) keeps any one read small,
  cost-aware clearing and eviction keep the context well under the trigger, and notes plus the read list carry
  facts across the compactions that do happen.
- Without notes the long-read task fails at the default trigger too, with no compaction at all: cleared facts are
  re-read one doc at a time and the 64-step budget runs out. That is re-reading cost, not a loop.
- I tried a stop for the loop the paper describes (a read made again after its earlier copy was cleared is never
  cleared again, `reread_pin`): no change in any cell (longread without notes 0/30 either way, needle 18 and
  24/30 either way). Not committed.

## Conclusion
Nothing to build for livelock in this harness as configured; the safeguards against it are notes, the read list
and 100-line reads, all on. ws/evals: a forced-livelock arm would need a task whose answer needs one input larger
than the trigger in a single read with read_window off; that is the case the paper hit and ours avoids by design.
