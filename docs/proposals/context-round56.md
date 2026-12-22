# Context round 56: clear old results only between user turns? (lead round 43 candidate)

Candidate (Google talk, AIE Sydney, unofficial notes): trim old tool outputs only between user turns and keep
full documents in a searchable store; trimming within a turn broke their prompt cache.

## Arm
Almost every suite family is one user turn, so "only between turns" means no clearing inside the task:
`recommended|-episode_eviction|clear_trigger_tokens=100000000` (age-based clearing never triggers; compaction
and everything else unchanged). Seeds 2400-2404, all 24 families, 3 profiles, 360 pairs.

## Result
Solved 318 -> 305, W/L 2/15, cost +39.1%, per solved task $0.1703 -> $0.2471. Largest: rulekeep +114%,
longread +83%, heldvalue +61%, benchreport(_bp) +52-53% with 3 and 5 fewer solved, plangoal +46%.

## Reading
The cache cost the talk describes is real, and the preset already prices it: cost_aware_clearing clears inside a
turn only when the tokens freed, read again on the turns likely left, outweigh re-writing the cache after the
first cleared result; clear_trim_head keeps small early results out of a batch. Round 43's audit put what is paid
twice at 6% of input spend. Waiting for a turn boundary instead gives up the clearing that long single-turn
tasks need. The archive behind cleared results (archive_cleared, on) plays the role of their searchable store.

No change.
