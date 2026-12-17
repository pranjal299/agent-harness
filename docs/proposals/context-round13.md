# Context round 13: where eviction starts

Branch ws/context. `evals.ablate` over all 15 families, weak/mid/strong, 20 seeds, paired against `recommended`
(`R+EA` = recommended with `+episode_eviction +archive_cleared`). Raw episodes:
agent-harness-results/context-round13-{trigger,trigger-b,final}/episodes.jsonl.

## Episode trigger sweep (`context.episode_trigger_tokens`), with batched_clearing

| trigger | successes gained (of 2,700) | cost vs recommended |
|---|---|---|
| 4k | +70 | -10.8% |
| **8k (new default)** | **+70** | **-10.8%** |
| 12k | +68 | -9.8% |
| 16k (old default) | +68 | -7.8% |
| 32k, 48k | +7 | 0% (eviction never fires; clearing at 30k comes first) |

4k and 8k are identical because batched_clearing already waits for 4k of freeable output. 8k gains come from
longread (-26 to -28% vs -19 to -20%) and planlist (-13 to -14% vs -6 to -7%); no family loses a success, and the
largest cost rise is +4% (needle, strong).

## Bug found by the round 11 guard, fixed

At 8k without batching, tests/test_context_budget.py failed on benchreport_bp (4 successes down to 1). `evict_common_min`
counted identifiers only in results not yet evicted, so once early docs were evicted the shared header fell under the
threshold and counted as a use again. Identifiers are now kept in each result's meta when first seen, and evicted
results still count. After the fix, at 8k:

| R+EA at 8k | successes | cost | worst family cost |
|---|---|---|---|
| with batched_clearing | +70 | -10.8% | +4% (needle strong) |
| without | +69 | -12.6% | +7% (checklist weak), safety mid +5% |

## Proposal

Same as context-round12.md (turn on episode_eviction, archive_cleared and batched_clearing in the recommended preset),
now with the eviction trigger at 8k (this branch's default). The pinned budget test is re-pinned to the 8k numbers.
