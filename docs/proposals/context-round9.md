# Context round 9: where clearing should start, and evicting only what was used

Branch ws/context. 40 seeds per arm, SimModel weak/mid/strong, deltas against `full` with 95% bootstrap intervals.
Raw numbers: agent-harness-results/context-round9-results.json.

## 1. The clearing trigger (core param `clear_trigger_tokens`, owned by the lead)

Round 8 found that clearing old tool results at 30k hurts benchreport, where the model must report 24 tuning values it read
earlier. Moving the trigger to 50k, 70k or 100k gives identical results, so the gain is all there by 50k:

| benchreport success | weak | mid | strong |
|---|---|---|---|
| full (clear@30k) | 12.5 | 62.5 | 80.0 |
| clear@50k | 32.5 | 95.0 | 97.5 |

It costs +11 to +15% on benchreport and +16 to +18% on longread (success unchanged there); needle and bugfix never reach 30k.
The cause is cleared tuning docs plus a model that sometimes guesses instead of re-reading (the sim's `p_hallucinate`).

## 2. New param `context.evict_requires_use` (default now True)

`episode_eviction` drops an exploration result once a later step has acted. The plain rule counts any later action,
for example a note about a different doc, so a read whose finding was never written down can be dropped. With
`evict_requires_use`, a result is evicted only once a later successful action carries the file's path or one of the
result's identifier-like tokens (4+ chars with a digit or one of `_ . / = :`). A result with no such tokens falls back
to the plain rule.

| config | longread success | benchreport success | cost vs full |
|---|---|---|---|
| weak: full | 67.5 | 12.5 | 0 |
| weak: +episode_eviction, plain | 67.5 | 12.5 | -15 to -19% |
| weak: +episode_eviction, use | **95.0** [+15,+42] | **87.5** [+62,+88] | -18 to -19% |
| mid: full | 92.5 | 62.5 | 0 |
| mid: +episode_eviction, use | 97.5 | **97.5** [+20,+50] | -17 to -20% |
| strong: full | 97.5 | 80.0 | 0 |
| strong: +episode_eviction, use | 100 | **100** [+8,+32] | -16 to -20% |

- It beats clear@50k on success and costs less; adding clear@50k on top changes nothing (eviction keeps the peak near 16k).
- needle: success unchanged, cost +6% vs full (plain eviction was -5%), because unreferenced reads now stay.
- bugfix: unchanged everywhere.
- With notes_memory off, eviction never fires and `use` changes nothing (checked on all three families).

Why it works in the sim: a note call is sometimes malformed and fails (`p_malformed`: 8% weak, 3% mid, 0.5% strong), and
the oracle does not retry it. Under the plain rule the read is evicted at the next successful action anyway and the fact
is lost; under `use` it stays until a note actually holds it.
A real model also skips or garbles notes, so the mechanism should carry over, but the size of the gain tracks the sim's
note-failure rate. Identifier matching can also give false "used" hits on common tokens in a real repo, which makes it
evict more, not less. Worth a live check before trusting the numbers.

## Proposal to the lead

1. Turn `episode_eviction` on by default, with `evict_requires_use` (this branch's default). Best arm on every family:
   +5 to +75 points success where it matters, -16 to -20% cost, +6% cost on needle.
2. If eviction stays off, raise `clear_trigger_tokens` from 30k to 50k: +18 to +32 points on benchreport for +11 to +18% cost.
3. Both rest on sim assumptions (guessing instead of re-reading; dropped notes). A small live run would settle them;
   that spends money, so it waits for Pranjal's yes.
