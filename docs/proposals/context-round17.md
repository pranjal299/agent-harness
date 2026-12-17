# Context round 17: cost per solved task, a status footer, and lost reasoning on the new preset

Rebased on main 818f9cd (round 4 merges, the adapter that keeps thinking, `code_mode` in the preset). 236 tests pass
before this round's additions.

## Cost per solved task
HarnessTax (arXiv 2612.05657) asks for cost per solved task beside the pass rate, because harness changes move
cost far more than success. `evals/context_ablation.py` and `evals/thinking_binding.py` now print a `$/solved`
column.

## Status footer (Freehand, arXiv 2612.02442), flag `status_footer`, off
A numbers-only line, `[status] turn 12 of 40 | context 23.4k of 128k tokens (18%) | cost so far $0.41`, added as a
tail note to the newest tool result before that result is first sent, and never changed after. It therefore adds
no history edits: with clearing and eviction off, the ThinkingBinding edit count stays at 0 with the footer on
(tests/test_status_footer.py). It must not go in the system prompt or be rewritten each turn, which would break
both the cache and preserved thinking.

Suite, 20 seeds per family (agent-harness-results/context-round17/):

| profile | config | successes | cost | $/solved | reasoning lost |
|---|---|---|---|---|---|
| mid | recommended | 343 | $49.37 | $0.144 | 50.0% |
| mid | + status_footer | 343 | $50.37 | $0.147 | 52.6% |
| weak | recommended | 305 | $56.61 | $0.186 | 49.8% |
| weak | + status_footer | 302 | $57.82 | $0.191 | 51.3% |

The footer costs about 2% and changes nothing else here, as expected: the simulator does not react to it. The
slightly higher loss comes from longer tool results reaching the clearing trigger a little sooner. Off by
default; real-model run C5 ($30 cap) queued. `status_footer` is added to RECOMMENDED_OFF in harness/recommended.py
(one line, so tests/test_recommended.py keeps passing), for the lead to merge.

## Lost reasoning on the new preset
About half of all turns still lose their reasoning to our clearing and eviction (50.0% mid, 49.8% weak), the same as
round 14. The lead's adapter now replays thinking only while the prefix is unchanged, so this is no longer an API
error risk, only a quality question for run C4. C4's prerequisite is done except for a switch that replays no
earlier thinking, for its baseline arm (live-runs-queue.md).

## Backlog picks
- Earlier trigger with search over compacted history, frozen prefix per window: round 16 (frozen windows lose
  tasks and cost 20 to 64% more in the sim; search over history is not sim-testable).
- Rolling summary at a threshold (OpenHands): this is our compaction already (keep-tail at 0.75). Its effect on kept
  thinking is in C4's append-only and simple-compaction comparisons.
- Staged checkpoints (MiMo): round 15, not sim-testable.
- Recursive long input as a variable (RLM): the sim's oracle policies would have to be written to slice the
  variable, so a sim result would only echo that choice. Closest pieces: `spill_to_file`, `code_mode`. Live-run idea
  for ws/tools and ws/context together; not built.
