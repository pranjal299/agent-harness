# Context round 26: observational memory, and a correction to round 25

## Correction to round 25 (`rule_compaction`)
Round 25 reported that, where compaction fires on its own (longread, weak, compaction_trigger 0.15), rule_compaction
took success from 60% to 85% (+25 [+5, +45], 20 seeds). That does not hold. On today's main (read ledger on, round 10
tool flags) the same 20 seeds give 60% vs 65%, and 60 seeds give:

| config (longread, weak, trigger 0.15, 60 seeds) | success | cost per run | cost per solved task | compactions |
|---|---|---|---|---|
| preset | 66.7% | $0.431 | $0.647 | 1.0 |
| preset + rule_compaction | 65.0% | $0.411 | $0.633 | 1.0 |
| preset + observational_memory | 61.7% | $0.402 | $0.653 | 2.1 |

Paired: rule_compaction -1.7 pts [-5.0, 0.0], cost -4.7%; observational_memory -5.0 [-21.7, +11.7], cost -6.7%.
Without the ledger (20 seeds) rule_compaction was 70% vs 65%, so the round 25 figure was mostly seed noise in a
20-seed, one-family sample, which I should not have led with.

On the forced-compaction probe against today's preset (ledger on), rule_compaction is +2.5 pts [-0.3, +5.6], steps
-1.6, cost -$0.019 per episode (-5%); needle 0% vs -14% at 50% (partly the needle oracle, round 24), longread -8% vs
-11%, rulekeep -8% vs -6%.

**Revised proposal: leave rule_compaction off.** It is about 5% cheaper and roughly even on success in the simulator,
which is not enough to swap the compactor without a real-model run. Live run C6 (docs/proposals/live-runs-queue.md)
covers it. Lead: please disregard round 25's "turn it on".

## Round 26: `observational_memory` (off)
Lead's round 10 pick: observational memory (Mastra) as a compaction arm. An observer call turns the turns before the
recent tail into dated priority notes (`- [HIGH|MED|LOW] step N: ...`) once that span passes `observe_trigger_frac`
(0.4) of the compaction trigger, so the context never gets near full; the notes sit in the first message and are
appended, so the prefix is stable between observations. A reflector call merges the log past `reflect_tokens` (3000).
A forced compaction observes too.

Forced-compaction probe (12 seeds, 3 profiles, 3 families), paired against today's preset: +0.9 pts [-0.9, +4.3],
steps -0.1, cost -2%. It behaves like the summary it replaces, which is what the simulator's compactor models.
Where compaction fires on its own (table above): -5.0 pts [-21.7, +11.7], cost -6.7%, 2.1 observer calls per run.
Gate: not run; the flag stays off and the main suite's runs never reach the observer's threshold.

**Decision: off.** No gain in the simulator. Its claimed strengths (a cache-stable prefix and dated, prioritized
notes) are things the simulator does not value beyond token cost; a real-model arm could be added to C6 later.

Raw results: agent-harness-results/context-round26/.
