# Context round 57: superseded marks in notes (lead round 44 candidate)

Candidate (Tencent, arXiv 2612.30884): at write time decide replace vs add; keep the retired record, linked.

## How often notes hold two values for one key (preset, seeds 2500-2504, 26 families, 3 profiles)
Counting KEY=value pairs in NOTES.md at the end of each run:
| family | runs with notes | runs where a key has two values | of those failed |
|---|---|---|---|
| longread | 15 | 15 | 0 |
| heldvalue | 15 | 15 | 1 |
| benchreport_bp | 15 | 1 | 1 |
| benchreport, plangoal, rulekeep | 45 | 0 | 0 |

So superseded values do sit in the notes wherever a task updates a value (longread's budget code, heldvalue's
build number), in every such run.

## Why not built now
The simulated model resolves two values the way a careful reader would: the later statement wins (the oracles
sort by position). A mark on the older note therefore cannot change any outcome here, and building it would be
code with no evidence behind it. Whether a real model picks the stale value from a list of notes is the open
question: a live arm on longread and heldvalue (notes with and without a superseded mark) would settle it, and
the counts above say where to look. Parked with that note; held_value_check already covers the case where the
source file changed.
