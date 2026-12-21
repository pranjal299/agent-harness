# ws/evals round 30: hardened variants of saturated families (mostly a negative result)

Backlog row (intake 30 candidate for ws/evals): harder variants for saturated families, accepted only with an
oracle that passes both (GEvol, arXiv 2612.29820). Round 29: 11 of 24 families at 95% or more for every profile on
the preset, including five of the gate's six pinned families (bugfix, needle, longread, stale, planlist).

## What changed in evals/

- `evals/hardened.py`: `family@hardN` scales a family's size knobs by N = 1.5, 2 or 3 (longread: lines per doc;
  needle: lines per log; bugfix: padding, one more bug a level, 6 more steps a level; planlist: items and steps).
  `accept` keeps a level only if the oracle still solves it under full and minimal and the preset leaves headroom
  (some profile below 95%, some above 5%). Resolved through `style_family`; not in `FAMILIES`.
- `evals/data/hardened_seeds_0-19.md`; `tests/test_evals_hardened.py` (2 tests).
- stale has no size knob, so it has no variant.

## Result (simulated; preset; 3 profiles; 20 seeds)

| variant | oracle solves | preset weak / mid / strong | accepted |
|---|---|---|---|
| longread x1.5 | yes | 100 / 100 / 100% | no, still saturated |
| longread x2, x3 | no | 0 / 0 / 0% | no |
| needle x1.5, x2, x3 | yes | 95 / 100 / 100% | no, still saturated |
| bugfix x1.5 | no | 90 / 90 / 90% | no |
| bugfix x2 | yes | 90 / 95 / 95% | yes (5-10 points of headroom) |
| bugfix x3 | yes | 95 / 100 / 100% | no |
| planlist x1.5, x2, x3 | yes | 100 / 100 / 100% | no (cost up to 5.5x) |

- More volume does not make these families harder in the sim. Their misses come from the scripted model's per-step
  error rates, not from size: needle is grep-driven, so log length doesn't matter, and planlist just costs more.
- longread falls off a cliff at twice the doc length, the oracle included. Docs past 100 lines are paged by
  read_window, and the family's oracle reads each doc once, so it never sees a fact past line 100. That is the
  task's oracle, not a harness fault; the acceptance rule rejects it as intended.
- Only bugfix x2 passes, with little headroom.

## For the lead

- Keep the gate's pinned families as they are; these variants would not make the gate more sensitive. The auto
  family selection (families each changed flag moves) is what gives the gate its signal.
- Headroom in the sim needs harder decisions, not more of the same: more confusable siblings, more stale or
  misleading text, more faults. Those would be the next variants if wanted.
