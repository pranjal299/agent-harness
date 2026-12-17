# Context round 12: eviction across the whole suite, and a gap in the recommended preset

Branch ws/context. `evals.ablate` over every family in evals/suite.py FAMILIES (now with benchreport and
benchreport_bp), weak/mid/strong, 20 seeds, paired against `recommended`. Raw episodes:
agent-harness-results/context-round12-suite-{b,c,d}/episodes.jsonl.

## 1. Finding for the lead: episode_eviction and archive_cleared are not on in `recommended`

`register_flag(..., default=False)` flags are off in `HarnessConfig.full()`, and `recommended()` is `full()` minus
RECOMMENDED_OFF. So `recommended().on("episode_eviction")` and `.on("archive_cleared")` are both False, although
harness/recommended.py lists them as "left on". It also means the leave-one-out rows `-episode_eviction` and
`-archive_cleared` in the round 2/3 reports removed a flag that was already off, so "no harm in the suite" was not
measured. (Other default-off flags are all in RECOMMENDED_OFF already, so only these two disagree with the docstring.)

## 2. With them on, across all 15 families

Successes gained out of 20 per profile (weak | mid | strong) and cost change, vs `recommended`. Config names use
the new `|` modifiers in evals/suite.py.

| family | `+episode_eviction +archive_cleared +batched_clearing` | same, plain eviction rule |
|---|---|---|
| benchreport | +14 / +9 / +4, cost -15 to -18% | +0 / +2 / +1, -14 to -16% |
| benchreport_bp | +14 / +16 / +5, -17 to -20% | +0 / +3 / +0, -14 to -18% |
| longread | +6 / 0 / 0, -19 to -20% | -2 / -1 / 0, -20% |
| planlist | 0, -6 to -7% | 0, -6 to -7% |
| fanout | 0, -5% weak | 0, -5% weak |
| needle, needle_crash | 0, +3 to +5% | 0, -2 to -5% |
| checklist | 0, 0% | 0, -13 to -15% |
| bugfix, bugfix_hard, stale, catalog, safety, planfan, planmaze | no change | no change |
| **all 2,700 episodes** | **+68 successes, cost -7.8%** | +3 successes, cost -10.4% |

No family loses a success with the recommended set.

## 3. Why batched_clearing belongs with evict_requires_use

Without batching, `evict_requires_use` cost +10 to +12% on checklist and +5 to +8% on needle vs no eviction at all:
it evicts a few results at a time as each gets used (checklist mid: 1.6 evictions freeing 2.6 results, peak unchanged),
and every eviction rewrites the cached prefix. `batched_clearing` (skip an eviction that frees under 4k tokens, round 5)
removes that: checklist back to 0%, needle +3 to +5%, the gains elsewhere unchanged. Under the plain rule batching
changes nothing (round 5), so it is safe to pair them.

## 4. Tried and dropped: evict unused reads after N actions (`context.evict_max_age`, default 0 = off)

At N=8 or 16 it gives back most of the benchreport gain and costs +49 to +67% on checklist (an aged-out result that is
still needed is read again, then aged out again). Kept as an off-by-default param with a test, not recommended.

## Proposal

Turn on `episode_eviction`, `archive_cleared` and `batched_clearing` in the recommended preset, with
`evict_requires_use` and `evict_common_min` at their branch defaults. Two ways, the lead's call:
- flip their `default` to True in harness/context/flags.py (also changes `full()`, so every workstream's baseline
  moves; leave-one-out then measures them), or
- add them in `recommended()` with `.with_(...)`, keeping `full()` as it is.

Either way the sim caveats of rounds 9 and 10 stand; live run C1 in live-runs-queue.md tests the core claim.
