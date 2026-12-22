# Context round 48: a reuse signal for episode eviction

Lead round 33 candidate (ContextRender, arXiv 2609.37743: keep whole results by recency, relevance and
exact-value reuse): a result whose values later calls keep using is not spent.

## The setting: `context.evict_keep_reused` (default off; `evict_reuse_min`, default 2)
Episode eviction and age-based clearing skip a result whose identifiers (or path) appear in at least two later
successful actions. Copies into notes, the todo list or memory do not count: the value lives on there. One use
is spent, as before. Stat: evict_kept_reused. It generalises round 46/47's `clear_skip_tools=load_skill`:
a skill body that every write draws on is kept without naming the tool, and so is any other shared input.

## Two versions that did not hold (seeds 1600-1604, all 24 families, 3 profiles, preset baseline)
- Counting notes as use, and keeping anything the newest action used: cost +22.8% (longread +44%, heldvalue
  +41%), W/L 6/5. Notes copy every read's values, and the newest-action rule made a result flip between kept
  and evicted, so evictions came in more batches, each re-writing the cache.
- Notes excluded, newest-action rule kept: +1.4%, planlist +28% (re-written cache tokens 3.9k -> 16.3k on one
  run, same flipping).
- Final (notes excluded, two uses): W/L 0/0, cost -0.1%.

## Held out
| | preset | + evict_keep_reused | + clear_skip_tools=load_skill (round 47) |
|---|---|---|---|
| skillproc, seeds 1500-1529, 3 profiles | 15/90, $2.06 per solved | 84/90, $0.354 | 84/90, $0.354 |
| all 24 families, seeds 1610-1629, 1,440 pairs | 1265 solved | 1265, W/L 0/0, cost +0.0% | |

Main gate: PASS, identical (28.7 steps, $0.1828 per solved task; context-round48/gate.json).

Limit: a result used once is still evicted before its second use if an eviction pays in between. In the
preset that does not happen to a small early result (clear_trim_head keeps it out of the batch), which is why
skillproc matches the tool-specific setting; tests/test_evict_keep_reused.py checks the rule itself.

## Proposal
Turn on `context.evict_keep_reused` in the preset instead of `clear_skip_tools=load_skill`: the same gain on
the skills task, no change on any other family, and it covers shared inputs that are not skills.
