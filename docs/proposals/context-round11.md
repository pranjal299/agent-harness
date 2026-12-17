# Context round 11: efficiency regression guard

From the research log (efficiency regression tests on pinned tasks: scaffold changes can raise cost with no
accuracy gain). New test `tests/test_context_budget.py` runs pinned simulated episodes (mid profile, seeds 0-3) of
longread, benchreport and benchreport_bp under `full` and `+episode_eviction` (with `evict_requires_use`) and fails
when successes drop, or cost or peak context grow more than 5% over the recorded numbers. It also checks that eviction
stays at least 10% cheaper than `full` with no fewer successes. About 4 seconds.

Pinned at round 11 (mid, 4 seeds):

| family / config | successes | cost $ | peak tokens |
|---|---|---|---|
| longread / full | 4 | 1.783 | 29,846 |
| longread / +episode_eviction | 4 | 1.416 | 15,749 |
| benchreport / full | 2 | 1.384 | 29,778 |
| benchreport / +episode_eviction | 4 | 1.168 | 15,984 |
| benchreport_bp / +episode_eviction | 4 | 1.181 | 15,901 |

Proposal: when the lead merges ws/context, keep this test in the suite. It needs benchreport (ws/context) in the tree.
A change that is meant to move these numbers updates PINNED in the same commit with the reason.

Ideas from the log checked and set aside this round:
- Keep errors in context (Manus): the SimModel only repeats the latest failed call, which clearing never removes
  (clear_keep_last 4), so the sim cannot show an effect. Needs a real model; not queued yet.
- Rolling structured summary (OpenHands): same as round 6, the sim ignores the summary prompt (C3 in live-runs-queue.md).
