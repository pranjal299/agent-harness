# Context round 43: where does the preset still pay to re-write its prompt cache?

No pick for ws/context in round 28. Prompted by two log items: the Frames ledger (arXiv 2612.25352: cache
writes were 9.3% of tokens but 54-68% of input spend) and the cache defect audit (arXiv 2612.11850: four
defect classes re-billed context the session had already paid for; fixing them halved a 12-turn session).

## Method
`evals/cache_breaks.py` attribution (round 6), run on the shipped preset over all 24 suite families,
3 profiles, fresh seeds 950-951 (144 runs, 125 solved). Each re-written token (already cached, then paid
again at write price because an earlier block changed) is charged to the first block that changed.
Script and raw rows: agent-harness-results/context-round43/.

## Result
| profile | cache hit | writes, share of input spend | re-written after a break |
|---|---|---|---|
| weak | 88.0% | 63% | 11.0% of writes, 6.9% of input spend |
| mid | 86.4% | 66% | 8.9% of writes, 5.9% |
| strong | 85.7% | 68% | 7.3% of writes, 4.9% |
| all | 86.8% | 66% | 9.1% of writes, 6.0% |

By the first block that changed: read_file results 6.5% of writes, todo_write 1.5%, list_dir 0.9%,
user 0.2%, nothing in tools or system.

## Reading
- Writes are two thirds of input spend, as in the Frames workspace, but 91% of them are new content written
  once (each turn's own messages). Only 6% of input spend is paid twice.
- All of that comes from clearing old tool results (episode eviction and age-based clearing). Both are
  already gated by cost_aware_clearing, which clears only when the tokens freed, read on the turns likely
  left, outweigh rewriting the history after the cleared result. Round 42 leave-one-out: taking the gate
  out costs checklist +6%; taking eviction out loses 15 of 345 tasks and costs +20%. So these breaks pay.
- None of the 2612.11850 defect classes shows here: the tool list and system prompt never change mid-run,
  tail notes are appended to the newest result, and no annotation edits an earlier message (the user 0.2%
  is the first message rebuilt at compaction in the few forced cases).

No change proposed. Nothing in the preset re-bills cache it could keep.
