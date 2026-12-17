# ws/context round 3: typed-episode eviction

Idea (research log, Dec 17: "structured context eviction by typed episodes (exploration vs action)
instead of summary compaction"). Exploration results (read_file, grep, list_dir, read_notes,
memory_view, search_tools, load_skill) are only inputs to a later decision. Once a later
*successful* action (an edit, write, command, note, todo update) has used them, they are spent.

## What is on the branch
- Flag `episode_eviction` (area context, default off in code), param `context.episode_trigger_tokens`
  (default 16k). In `manage()`, before the usual clearing and compaction: when context is over the
  trigger, `evict_episodes()` replaces every exploration result older than the latest successful action
  with a stub naming the call ("evicted after use ... re-run the call if you need it again"). Results of
  actions and the current open exploration run stay. Clearing and compaction still run after it.
- First version counted any action as consuming. A malformed `note` then evicted the read it was
  meant to record (weak longread success fell 65% -> 27.5%). Now a failed action consumes nothing.
- Tests in tests/test_context_flags.py (evicts after use, failed action does not consume, off by default).
- `evals/context_ablation.py` takes `CTX_FAMILY=longread|bugfix|needle` (needle read from the ws/evals
  branch) and `--configs=a;b;c`.

## Evidence (40 seeds x 3 profiles, paired, on main dff5bf2 with the repeatable-eval fixes)
Raw results: /mnt/project-files/agent-harness-results/context-round3-results.json (kept out of git).

| family | profile | full | trigger 8k: success diff, cost | trigger 16k: success diff, cost |
|---|---|---|---|---|
| longread | weak | 65.0 | -10 [-22,0], -30% | -2 [-12,+8], -19% |
| longread | mid | 92.5 | -2 [-8,0], -30% | -2 [-8,0], -20% |
| longread | strong | 97.5 | +2 [0,+8], -29% | +2 [0,+8], -20% |
| needle | weak | 97.5 | 0, -21% | 0, -6% |
| needle | mid | 100 | 0, -18% | 0, -5% |
| needle | strong | 100 | 0, -17% | 0, -4% |
| bugfix | all | 100 | 0, 0% (peak context under 8k, never fires) | same |

Peak context drops from about 30k to 9k (8k trigger) or 16k (16k trigger) on longread.
The bugfix rerun uses the stale-bytecode fix now on main; it was never affected because eviction does
not fire there.

The weak longread loss at 8k comes from one path: a note fails, the agent moves on, and the read it came
from is evicted at the next successful action, so the fact has to be re-read or is guessed at the end.
With plain clearing at 30k the read was still in context.

## Proposal for the lead
Turn `episode_eviction` on in `recommended()` with the 16k default: about 20% lower cost on longread
and 4-6% on needle, no success change outside noise for any profile. The 8k trigger saves 17-30% but
is borderline for weak models on longread (-10 [-22,0]); use it only for strong models. It leans on
notes: it removes what was read once an action happened, so it should stay paired with `notes_memory`.
If ws/evals' report applies its Bonferroni gate to success, this is a cost-only KEEP.
