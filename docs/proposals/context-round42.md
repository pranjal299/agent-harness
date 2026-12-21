# Context round 42: leave-one-out of the context settings that are on

No new pick from the lead. Ten context settings are on in the preset; this checks that each still pays its way
next to the others. All 23 suite families, fresh seeds 900-904, 3 profiles (345 runs per config); the preset and
the preset with one setting taken out. Preset: 296/345 solved.

| taken out | runs better / worse without it | cost without it | where it shows |
|---|---|---|---|
| episode_eviction | 2 / 15 | +19.9% | benchreport 0/6 +35%, benchreport_bp 0/5 +42%, longread 0/3 +41%, plangoal 0/1 +43%, rulekeep +33%, planlist +18% |
| cost_aware_clearing | 0 / 0 | +0.8% | checklist +6% |
| repo_map | 0 / 0 | +0.4% | bugfix +12%, bugfix_hard +9% |
| compaction_read_ledger, keep_user_messages, rule_guard, cached_compaction, held_value_check, clear_before_compact, archive_cleared | 0 / 0 | +0.0% | nothing |

## What it shows
- No clash: taking any one out never helps on balance; the only two runs better without a setting are noise
  beside episode_eviction's 15 losses.
- episode_eviction carries most of the context layer's value in natural runs (a fifth of the cost and 15 tasks).
- Seven settings show nothing here, as expected: the preset no longer compacts in these runs (clearing and
  eviction keep the context small), rule breaks need a compaction or a rule the agent does not note, and the
  heldvalue task is not in the suite yet. Their evidence is the forced-compaction probes (rounds 24, 33, 34) and
  the heldvalue task (round 38), all at no cost here.
- ws/evals: the settings map cannot see these seven. A forced-compaction mode in the sensitivity map, and
  registering heldvalue, would let the map track them.

Docs only. Results: `/mnt/project-files/agent-harness-results/context-round42/`.
