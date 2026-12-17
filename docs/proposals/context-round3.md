# ws/context round 3: typed-episode eviction

Idea (research log, Dec 17: "structured context eviction by typed episodes (exploration vs action)
instead of summary compaction"). Exploration results (read_file, grep, list_dir, read_notes,
memory_view, search_tools, load_skill) are only inputs to a later decision. Once a later
*successful* action (an edit, write, command, note, todo update) has used them, they are spent.

## What is on the branch
- Flag `episode_eviction` (area context, default off in code), param `context.episode_trigger_tokens`
  (8k). In `manage()`, before the usual clearing and compaction: when context is over the trigger,
  `evict_episodes()` replaces every exploration result older than the latest successful action with a
  stub naming the call ("evicted after use ... re-run the call if you need it again"). Results of actions
  and the current open exploration run stay. Clearing and compaction still run after it as before.
- First version counted any action as consuming. A malformed `note` then evicted the read it was
  meant to record (weak longread success fell 65% -> 27.5%). Now a failed action consumes nothing.
- Tests in tests/test_context_flags.py (evicts after use, failed action does not consume, off by default).
- `evals/context_ablation.py` takes `CTX_FAMILY=longread|bugfix|needle` (needle read from the ws/evals
  branch without copying it) and `--configs=a;b;c`.

## Evidence (40 seeds x 3 profiles, paired)
Raw results: /mnt/project-files/agent-harness-results/context-round3-results.json (kept out of git).

| family | profile | full success | +episode_eviction success (diff) | cost | peak context |
|---|---|---|---|---|---|
| longread | weak | 65.0 | 57.5 (-8 [-18,+2]) | -31% | 29.6k -> 9.2k |
| longread | mid | 92.5 | 90.0 (-2 [-8,0]) | -30% | 29.6k -> 8.5k |
| longread | strong | 97.5 | 100 (+2 [0,+8]) | -29% | 29.5k -> 8.2k |
| needle | weak | 97.5 | 97.5 (0) | -20% | 18.7k -> 8.2k |
| needle | mid | 100 | 100 (0) | -18% | 17.8k -> 8.0k |
| needle | strong | 100 | 100 (0) | -16% | 17.2k -> 7.9k |
| bugfix | all | | no effect: peak context stays under 8k, eviction never fires | | |

With the trigger at 16k the cost saving halves (longread -20%, needle -3 to -5%) and the weak longread
dip is -5 [-15,+5]. Bugfix moved by a few points between two identical runs of `full` (70% then 65% weak),
so its +/-5 differences are run-to-run noise, not the flag.

The weak longread loss comes from one path: a note fails, the agent moves on, and the read it came from
is evicted at the next successful action, so at the end the fact is only in a stale-free re-read or a
guess. With plain clearing at 30k the read was still in context.

## Proposal for the lead
Turn `episode_eviction` on in `recommended()`: 16-31% lower cost on both reading families, no
significant success change in any arm (the weak longread interval crosses zero). It leans on
notes: it removes what was read once an action happened, so it should stay paired with `notes_memory`.
If ws/evals' report applies its Bonferroni gate to success, this is a cost-only KEEP.
