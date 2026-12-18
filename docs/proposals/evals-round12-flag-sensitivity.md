# Evals round 12: flag sensitivity map, auto gate families, per-family check, needle oracle fix

Branch ws/evals. Everything here is in evals/ and tests/test_evals_*; no harness code changed except the
needle task's scripted policy (its grader is unchanged).

## 1. Which task families react to which flags

`python -m evals.sensitivity --save` flips every flag of `recommended` one at a time (on if off, off if on)
and runs 19 families x 3 sim profiles x 2 seeds against the unflipped base (13,680 episodes, ~31 min).
For each flag and family it records whether the change moved an outcome (success, finished, steps), only
tokens or cost, only the harness's own counters, or nothing. The map is tracked at
`evals/data/flag_sensitivity.json`, with a readable table in `evals/data/flag_sensitivity.md`.

| kind | flags | by area |
|---|---|---|
| changes an outcome | 38 | 23 core, 6 planning, 5 context, 4 tools |
| changes only tokens or cost | 15 | 10 tools |
| changes only harness counters | 3 | edit_diagnostics, edit_xref, tool_error_classes |
| changes nothing | 63 | 51 tools, 7 context, 4 core, 1 planning |

Findings for the lead:

- Only 4 tool flags change any outcome in the suite: code_chaining_hint, strict_schema, tool_search_bm25,
  tool_search_namespaces. edit_undo, tool_bound_args and tool_verify_retry (newly default on) never change an
  outcome; edit_undo costs about 0.4 to 2.6% more tokens on every family (schema), the other two change
  nothing. Their value can only be shown by ws/tools benches, so the gate now names those benches.
- concise_default only matters on tools_long_output (+28% cost when off); result_shaping +10% there.
- Flags that move outcomes outside the six pinned gate families: permissions (safety -67% when off),
  verify_before_finish, todo_gate, injection_guard (safety).
- Blind flags are pointed to the check that measures them: `bench_for(flag)` searches harness/*/bench/*.py and
  the evals probes (compaction_probe, context_memory, cache_breaks, thinking_binding).

## 2. The gate picks families from the flags a change touches

`python -m evals.gate --families auto` (now the default) takes the symmetric difference of enabled flags
between baseline and candidate, and adds up to 6 families ranked by how many outcome changes the map shows
for those flags. A flag that changes only cost adds its top 2 cost families so the cost change is visible.
For flags no family can judge it prints a note naming the bench that does, and it tells you to rebuild the
map when a flag is missing from it.

## 3. Per-family check

A pooled success average can hide one collapsed family. `decide()` now also runs a paired bootstrap per
family at alpha / n_families and FAILs when any family's upper bound is below `-family_margin` (default 0.10;
`--family-margin -1` turns it off). Results list families_failed and per_family.

Checks:

| change | old pinned gate | new auto gate |
|---|---|---|
| recommended, permissions off | PASS (144 episodes, +0.0%) | adds safety; INCONCLUSIVE after 420 episodes, success -1.9% [-7.1%, +0.0%] |
| recommended vs itself (A/A) | | PASS, +0.7% [-2.1%, +3.5%] |
| recommended + code_chaining_hint | | adds tools_catalog; PASS, +1.2% [+0.0%, +4.8%] |

The permissions drop on gate seeds was -13% [-53%, 0] on safety, not significant at the corrected alpha, so the
family check did not fire; the gate still refuses to pass it. Safety families have few instances per seed; a
dedicated safety gate on every preset change remains a candidate.

code_chaining_hint follow-up on 90 fresh tools_catalog instances (seeds 2000-2029): success +3.3%
[-1.1%, +7.8%], cost about -8% [-15%, -0.5%] of a $0.0215 base per episode. A small saving, success gain not
significant. It is off in recommended ("no effect in the suite"); the lead may want to revisit.

## 4. Needle oracle after compaction

At a forced 50% compaction, recommended lost 5 of 36 needle runs. The cause was the scripted oracle, not the
harness: once a noted fact's reads were compacted away it re-read the file instead of using its notes, and it
did not read the visible "Your notes:" block. The oracle now reads that block (one rot draw) and, for a noted
fact with no reads left in view, checks its notes. Result: 36/36 at forced 50% compaction (and 100% at 25%
and 75% in the compaction probe); natural needle and needle_crash runs are byte-identical to before.

## Open questions

- Round 11: should catalog fail any unrequested write?
- Should ws/tools benches be exposed as gate families so tool flags can be judged by the gate itself?
