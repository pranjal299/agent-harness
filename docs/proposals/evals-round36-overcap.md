# Evals round 36: overcap, a family whose needed value sits after a long list in one MCP result

Simulated runs only (SimModel weak, mid, strong). Asked for by the lead in round 38, to measure result_fit_structure
end to end (its bench only checks what a single result delivers).

## The family
`overcap` (evals/tasks/overcap.py, in EXTRA_FAMILIES): report_fetch returns one JSON report over 20k characters (45-80
records, each with a decoy code shaped like the answer). The prompt names the section holding the value; the agent
submits it with report_submit. Five layouts, one per seed in turn: a field after the list (warning code), a second
later list (refund id), a paging cursor, a summary after nested lists, a deep meta field. report_fetch takes an
optional `section`; after a result without the value, the model retries with the named section (prob. 1 - p_hallucinate)
or guesses, which picks a decoy. Grader: exactly one submission, equal to the value.

## Results (paired by seed and profile, 95% cluster bootstrap)
Data: evals/data/overcap_seeds_0-119.md and overcap_seeds_1000-1119.md (360 runs a config each).

| setting | success | decoy submitted | steps | cost a run |
|---|---|---|---|---|
| recommended | 94% / 96% | 0% | 3.2-3.3 | $0.019 |
| -result_fit_structure | 64% / 69% (-30 / -26 pts) | 28% / 25% | 3.8-3.9 | +16% |
| -result_shaping | same as preset | 0% | same | +136-141% |
| -tool_output_cap | same as preset | 0% | same | +46-48% |
| -result_tables | same as preset | 0% | same | +6% |

Every layout loses 21-35 points without the structural fit. With no cap at all the value is always delivered, so
success matches the preset, at about 1.5x the cost; without shaping it costs about 2.4x.

## What it means
result_fit_structure is worth about 26-30 points on this family at lower cost than either alternative that also
delivers the value. The preset's remaining 4-6% failures are premature finishes (the sim finishes before submitting),
the same in every arm.

## Caveats
- The size of the loss depends on how often a model guesses after a cut result instead of asking for the section;
  the sim guesses with p_hallucinate. A real model that always re-asks would lose steps and cost, not success.
- evals/audit.py only probes main FAMILIES (workspace probes), so overcap's grader is covered by its own tests
  (decoy rejected, exact value only), not by the audit table.

## Gate
overcap sits in EXTRA_FAMILIES. The sensitivity map (round 35) predates it; rebuild the map to let families_for()
pick it for result_fit_structure, result_shaping and tool_output_cap changes.
