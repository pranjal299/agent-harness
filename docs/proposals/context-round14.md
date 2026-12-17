# Context round 14: our history edits throw away a preserved-thinking model's reasoning

## The finding (research log, international labs watch)
MiniMax reports that keeping a model's earlier reasoning across tool calls, instead of dropping it, moved
Tau2 87 vs 64, BrowseComp 44.0 vs 31.4 and SWE-bench Verified 69.4 vs 67.2 (their M2 model, their numbers).
Anthropic's current models enforce the same idea ("preserved thinking"): Claude Opus 5.5 and Fable 5.1/5.2 bind
each thinking block to the exact conversation that produced it. Anything that edits history before a block
(clearing or evicting an older tool result, rebuilding the system prompt or tool list, keep-tail compaction)
invalidates every later block still in the transcript. On Fable 5.2 replaying an invalidated block is a 400 for
every account; on Opus 5.5 it may be. Removing all thinking, or a leading run of it, is allowed; provider-side
context editing and compaction do not count as edits. (Source: the Claude API reference shipped with Claude Code,
model-migration guide, "Breaking change 3".)

## What our harness does today
- `harness/models/anthropic.py` requests no thinking settings and parses only text and tool_use blocks, so on
  Opus 5.5 (thinking always on) every turn's reasoning is dropped before the next request. No 400, but 100% of
  the reasoning is lost. That is the lead's file; see "Proposal for the lead".
- Our context features are client-side edits. If the adapter did replay thinking, how much would they cost?

## Measurement (new: `harness.cache.ThinkingBinding`, `evals/thinking_binding.py`)
The tracker binds each assistant turn to the full digest of the request that produced it and counts turns whose
prefix later changes while they stay in the transcript (removed turns are not counted). 6 unit tests. The
simulated model has no thinking, so success and cost here are unaffected by the loss; this measures the
structural loss only. 15 suite families x 20 seeds = 300 episodes per row.

| mid profile | turns lost | requests that edit | successes | cost |
|---|---|---|---|---|
| recommended | **51.3%** | 547 | 290 | $48.82 |
| without batched_clearing | 60.0% | 1588 | 290 | $47.85 |
| without episode_eviction | 27.8% | 81 | 270 | $54.69 |
| no clearing, no eviction (append-only) | 0% | 0 | 284 | $58.74 (+20%) |
| clear_trigger_tokens 60k | 42.2% | 527 | 290 | $48.73 |
| clear_at_least 12k | 37.1% | 180 | 290 | $51.10 |
| clear_at_least 24k | 21.6% | 65 | 273 | $54.49 |
| trigger 60k + clear_at_least 12k | **28.0%** | 160 | 290 | $51.00 (+4.5%) |

Same pattern on the other profiles: weak 52.4% -> 42.9% (trigger 60k, $45.18 -> $45.01, 299 = 299 successes)
-> 27.5% (both, +4.0%, 299); strong 50.7% -> 42.8% ($57.13 -> $57.46, 246 = 246) -> 28.9% (both, +5.4%, 246 -> 238).
Todo recitation and the system prompt are already append-only (cache_friendly): no loss from them.
Compaction never fired on these runs, so keep-tail loss is untested here.

Why batching helps only partly: each edit lands far back in the transcript, so it invalidates every turn since
the previous edit. The loss is roughly the share of turns made before the last edit; only rarer, larger edits
(or no client edits) bring it down.

## Decisions
- Defaults unchanged. The simulator cannot weigh lost reasoning against saved tokens; on it, the recommended
  preset is still the best row. `clear_trigger_tokens=60000` is free on all three profiles (cost within 0.6%,
  identical successes) and cuts the loss by a fifth; it is the candidate default **for preserved-thinking
  models only**, pending C4.
- `ThinkingBinding` runs inside `CacheSimulator` on every simulated request, so any later context change can be
  checked for thinking loss with `evals/thinking_binding.py`.

## Proposal for the lead (models and core loop are yours)
1. Anthropic adapter: keep the assistant `content` as returned, thinking blocks included with their signatures,
   in `Message.meta`, and send it back unchanged. Request `thinking: {type: "adaptive"}` explicitly.
2. When the harness edits history before a turn, strip that turn's thinking block (and every later one) before
   sending, or send `thinking.block_binding.prefix_mismatch_behavior: "drop_block"` with the
   `thinking-binding-controls-2026-08-01` beta header. Without one of these, Fable 5.2 returns a 400 after the
   first clearing batch. `ThinkingBinding` already knows which turns those are.
3. Where the model preserves thinking, map `clear_old_tool_results` onto provider-side context editing
   (`clear_tool_uses_20250919`, beta `context-management-2025-06-27`, with trigger/keep/clear_at_least from our
   config): it clears the same results without counting as an edit. Episode eviction picks results by use, which
   the provider strategy cannot express, so it stays client-side and keeps its loss.
4. Compaction: keep-tail breaks the tail's thinking; with `compaction_keep_last=0` our compaction is the
   "simple compaction" shape the reference recommends.

## Real-model check
Queued as C4 in live-runs-queue.md (needs items 1-2 above first).
