# Context round 28: keep the user's earlier messages through compaction

## Idea
Qwen Code keeps every user message verbatim when it compacts. The Tübingen constraint-survival study
(arXiv 2610.31778) finds that rules given only in chat are dropped after compaction (about 36% of process and scope
instructions in SWE-chat). Our compaction rebuilds the first message from the newest prompt alone, so a rule from
an earlier turn survives only if the model wrote it into its notes or the summary.

## What was built
- Flag `keep_user_messages` (area context, default off), parameter `context.user_messages_chars` (6,000).
- `harness/context/userturns.py`: a middleware that records each user prompt at `on_start` (checkpointed), and
  `opening(agent)`, which every rebuild path now uses (summary compaction, rule compaction, reset, observational
  memory). Earlier prompts go in verbatim, newest first within the budget; an older one that does not fit is cut
  and marked.
- `tests/test_keep_user_messages.py` (4 tests): flag off loses the rule after a follow-up turn and a compaction;
  flag on keeps it exactly once under summary and rule compaction; off by default in both presets.
- `RECOMMENDED_OFF` gains `keep_user_messages` (one line).

## Results (simulated)
- Rule-survival probe, seeds 0-19, forced compaction at 25/50/75% of steps: recommended -12/-8/-12%, with the flag
  -12/-7/-8%.
- I traced the losses: they are early "All done." finishes, not broken rules. The preset's notes already carry the
  rule, because the simulated model always notes it. Without notes everything fails, so that arm tells nothing.
- Held-out seeds 100-139, longread + needle + rulekeep, 1,080 runs: +0.4 points [+0.0, +0.8] overall, rulekeep
  +1.1 [+0.0, +2.5], no extra cost or steps.

## Decision
Keep it off. The sim cannot value it because the simulated model never forgets to note a rule. A real model can.
Queued as C7 in `live-runs-queue.md` ($20 cap, needs Pranjal's yes and an API key).

Results: `/mnt/project-files/agent-harness-results/context-round28/`.
- Gate recommended+keep_user_messages vs recommended: PASS, +0.0% success, +0% cost, look 2, 144 episodes (the flag stays off, so the preset is unchanged).
