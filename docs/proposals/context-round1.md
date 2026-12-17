# ws/context round 1: clear-before-compact, rehydrate, longread eval

Raw results: /mnt/project-files/agent-harness-results/context-round1-results.json (kept out of git; large).

Branch `ws/context`, based on main 2a64847. Tests: `python -m unittest discover -s tests -t .` (30 pass).

## What is on the branch

| File | Change |
|---|---|
| `harness/context/flags.py` (new) | Registered flags `clear_before_compact` (default on) and `compaction_rehydrate` (default **off**), params in `extra["context.*"]` |
| `harness/context/manager.py` | `manage()`: when over the compaction trigger and the flag is on, clear old tool results first and compact only if still over. `compact()`: optional `rehydrate_reads()` re-reads the last 3 read_file windows (6k-token cap) into the compacted message |
| `harness/context/__init__.py` | imports `flags` so the flags register |
| `evals/tasks/longread.py` (new) | 32 docs x ~1.5k tokens, one owner fact each plus a budget code that is superseded later; answer.txt checked exactly; format-only verifier |
| `evals/context_ablation.py` (new) | Paired ablation of the context flags on longread (Wilson CI, paired bootstrap on success and cost) |
| `tests/test_context_flags.py` (new) | Mechanics tests with ScriptedModel, and the oracle solving longread under `full` |

No lead-owned file is edited. **Request to ws/evals / lead:** add `"longread": LongReadTask` to
`evals/suite.py::FAMILIES` when merging.

## Evidence (longread, 40 seeds per cell, simulated model)

`python -m evals.context_ablation --seeds 40`. Success %, difference vs `full` with a 95% paired
bootstrap interval, mean cost difference.

| Profile | Config | Success | vs full | Cost vs full |
|---|---|---|---|---|
| weak | full | 65 | | |
| weak | -clear_old_tool_results | 10 | -55 [-72,-38] | +80% |
| weak | -notes_memory | 0 | -65 [-80,-50] | +30% |
| weak | clear trigger at 100k (compaction fires first) | 62.5 | -2 [-12,+8] | +15% |
| weak | ... and -clear_before_compact | 10 | -55 [-72,-38] | +80% |
| weak | ... and -clear_before_compact, -compaction_rehydrate | 30 | -35 [-55,-15] | +61% |
| mid | -clear_old_tool_results | 95 | +2 [+0,+8] | +28% |
| strong | -clear_old_tool_results | 97.5 | +0 | +26% |
| strong | -notes_memory | 0 | -98 [-100,-92] | +75% |
| strong | -notes_memory, -clear_old_tool_results | 57.5 | -40 [-55,-22] | +29% |
| all | -compaction, -spill_to_file, -tool_output_cap | no change: clearing at 30k keeps peak context near 30k, so compaction never fires and docs sit under the cap |

Conclusions:
1. **clear_before_compact: keep on.** Neutral when clearing triggers first (the default 30k
   trigger); when the clearing trigger is late (the API default is 100k), it lifts weak from 10%
   to 62.5% and cuts cost by about 40%. Matches "The Complexity Trap" (observation masking matches
   LLM summarization at about half the cost, arXiv 2508.21433).
2. **compaction_rehydrate: keep off.** In the only regime where it fires, it lowered weak
   success from 30% to 10% (the re-attached docs add ~4.5k tokens at the start of the context,
   where they raise rot, and longread never needs a just-read file again). It may still help a
   coding task that edits the file it just read; that needs a bugfix-style test before turning on.
3. **clear_old_tool_results: keep on, with notes.** Cost -22 to -45% across profiles and a
   large success gain on weak; a small, not significant loss on mid (95 vs 92.5).
4. **notes_memory is what makes clearing safe** on this task. Caveat: the oracle never restates
   facts in its own reply text, so notes are its only durable channel; real models often do
   restate findings, so the size of the notes effect is overstated here.
5. The +470-500% cost for `-cache_friendly` comes from the shuffled tool order plus timestamp in
   the system prompt in the cache simulator; direction matches Manus's KV-cache lesson, the
   size depends on the simulator.

## Next round (ws/context)

- Reversible clearing: archive cleared outputs, `recall_output(id)` instead of re-running
  (arXiv 2610.10590 "agent-controlled forgetting"; only matters for non-idempotent or slow tools,
  so it needs a task with such a tool).
- Episode-based eviction from the research log: collapse a finished todo item's turns into one
  record (needs ws/planning's todos; will propose the hook here first).
- Memory folder across sessions (file-per-subject with an index frozen at session start), with a
  two-session eval.
- Clearing trigger relative to the window instead of a fixed 30k, and keep-by-tokens instead of
  keep-last-N.
