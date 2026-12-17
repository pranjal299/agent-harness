# Context round 16: a frozen prefix between compactions (research log)

## Idea (MiniMax Code, arXiv 2612.13801; HarnessTax, arXiv 2612.05657)
MiniMax Code freezes the prompt between compactions (no edits inside a compaction window, -95.9% uncached input)
and compacts earlier (0.6 instead of 0.95 of the window), with retrieval over the compacted history; the paper
says the gain is gone without retrieval. HarnessTax reports that aggressive compaction costs 13 to 24% success.
For us the appeal is preserved thinking: round 14 showed that clearing and eviction invalidate about half of the
replayed reasoning, while an append-only history invalidates none.

## Sweep
"Frozen" = recommended with `-episode_eviction|-clear_old_tool_results`, so the history is only edited when it is
compacted. 15 suite families x 20 seeds, `evals/thinking_binding.py`, results in
agent-harness-results/context-round16/.

| profile | config | reasoning lost | successes | cost |
|---|---|---|---|---|
| mid (128k) | recommended | 51.3% | 290 | $48.82 |
| mid | frozen, compact at 0.5 | 0% | 284 | $58.74 (+20%) |
| mid | frozen, compact at 0.3 | 1.1% | 269 | $64.89 (+33%) |
| mid | frozen, 0.3, keep_last=0 (simple compaction) | 0% | 280 | $59.58 (+22%) |
| mid | frozen, compact at 0.15 | 7.3% | 210 | $78.14 (+60%) |
| weak (64k) | recommended | 50.7% | 246 | $57.13 |
| weak | frozen, compact at 0.5 | 2.9% | 187 | $87.81 (+54%) |
| weak | frozen, compact at 0.3 | 7.0% | 168 | $89.48 (+57%) |
| weak | frozen, 0.3, keep_last=0 | 0% | 167 | $84.52 (+48%) |
| weak | frozen, compact at 0.15 | 18.2% | 161 | $93.98 (+64%) |

- Every frozen arm keeps almost all reasoning but loses tasks and costs 20 to 64% more. Compacting earlier makes
  both worse, which matches HarnessTax.
- Simple compaction (keep_last=0) is the only way to compact without invalidating any kept reasoning, and it is
  no worse than keep-tail compaction at the same trigger.
- The mid "compact at 0.5" row matches round 14's append-only row exactly, so compaction most likely did not fire
  there; the cost is the larger context itself.

## Retrieval over compacted history: not built
The simulator's knowledge comes from each task's oracle policy, which decides what to re-read. Whether it would use
a searchable archive of compacted history is something I would have to write into the policies, so a sim result
would only echo that choice. Our closest pieces already exist (`archive_cleared` for non-rerunnable output,
re-reading for files).

## Decision
Defaults unchanged. The sim cannot price what kept reasoning is worth (MiniMax M2 reports large gains), so the
trade between "clearing" and "frozen" stays a real-model question for queued run C4, which already has an
append-only arm. On 1M-window models these families should not reach a 0.5 trigger, so C4 needs no new arm.

## Other new log lines
- Freehand: a numbers-only status footer (turn, context, tokens, cost, time). The sim has no reaction to such a
  footer, so it can't be judged here; candidate arm for a later live run.
- HarnessTax output cap (-14 to 26% cost): tool-output caps belong to the tools workstream.
