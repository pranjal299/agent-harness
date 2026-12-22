# Evals round 35: the gate's sensitivity map was stale; rebuilt, and the gate now says when it is

Simulated runs only. Base: main after lead round 37.

## Why it matters
`gate.families_for()` adds to its six pinned families the ones where a changed flag is known to move outcomes, read
from evals/data/flag_sensitivity.json. That map was built on Dec 21 (main 239eb79, plus heldvalue), before the preset
gained load_skill protection, evict_keep_reused and clear_keep_last=20, and before the skills tasks existed.

## What was stale (old map vs rebuild on today's preset, 2 seeds x 3 profiles, 27 families, 27,378 runs)
- 12 flags were not in the map at all (ask_user, atomic_writes, capped_call_guard, guards_fail_closed,
  mcp_description_claims, provenance_network_sources, result_consistency_check, stale_lock_cleanup,
  taint_network_sources, tool_policy_strict_values, tool_subset, verify_escalation). The gate ran only the pinned six
  for them. Two of them move outcomes: ask_user (heldvalue, longread) and result_consistency_check (cost; adds mcpfaults).
- 3 families were missing: skillproc, skillrelease, livelock.
- 16 flags now move outcomes on families the old map did not list, mostly the new families (e.g. verify_before_finish,
  loop_detection, keep_errors, retry_backoff on livelock and the skills tasks; tool_output_cap on checklist;
  memory_folder on rulekeep). 1 flag moved off one family (status_footer, plangoal).
- For 14 one-flag-off candidates, the gate would now run a different family set (diff in
  evals/data/map_rebuild_round35_diff.txt). Example: removing clear_old_tool_results now runs livelock and skillproc.
- A first pass with one seed suggested 20 flags had dropped families; a second seed showed all but one were seed noise.
  So the map keeps 2 seeds.

## Changes
- Rebuilt and saved evals/data/flag_sensitivity.json (+ .md, flag_cost_loo.md) on today's preset, 27 families.
- The map's meta now stores a fingerprint of the base preset (every config field and extra setting).
- `evals.sensitivity.staleness()` lists why a saved map may not match: preset changed (names the settings), flags or
  families missing, no fingerprint. `python -m evals.gate` prints these as "stale map:" notes before the run.
- tests/test_evals_map_staleness.py.

## For the lead
A preset change now shows up as a stale-map note on the next gate run. Rebuilding takes about 50 minutes on 4 workers
(`python -m evals.sensitivity --families <all 27> --seeds 2 --save`); the gate still runs with a stale map, it just
says so.
