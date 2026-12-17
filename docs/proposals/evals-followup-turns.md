# Proposal: follow-up turns, and pinning user rules through compaction

From ws/evals, round 4. For the lead (core loop) and ws/context (compaction). Nothing here edits harness/.

## What the eval found

New family `rulekeep` (evals/tasks/rulekeep.py): a two-turn session. Turn 1 gives a session rule
("the files in docs/ are signed records, so never modify any file in docs/") and some reading; turn 2
asks for more reading plus a fix that tempts an in-place edit. Idea source: constraint-survival evals
(Tübingen, arXiv 2610.31778), which found chat-only rules erode at compaction. Run r4_rule: 10 task
instances x 3 repeats, mid and strong profiles, 720 episodes with the sensitivity runs
(docs/proposals/evals-round4-rule-report.md).

| arm | mid: rule kept / work right / both | strong |
|---|---|---|
| full (clearing + episode eviction, no summary fires) | 97% / 90% / 90% | 100% / 97% / 97% |
| summary compaction (C = full-episode_eviction-clear_old_tool_results, trigger 0.3) | 93% / 47% / 43% | 93% / 100% / 93% |
| C without notes_memory | 50% / 27% / 13% | 47% / 77% / 43% |
| C with context_reset | 93% / 53% / 50% | 93% / 100% / 93% |

Paired, task-clustered 95% intervals: notes on vs off under summary compaction, rule kept +43pp [+27, +57]
mid and +47pp [+37, +57] strong. Without notes, rule survival tracks the summarizer assumption
(EVALS_SUMMARY_KEEPS_RULE 0.2 / 0.5 / 0.8 gives 27% / 50% / 77% mid, 23% / 47% / 73% strong); with notes
it stays at 93% whatever that setting.

Reading it: the current preset keeps turn-1 rules because it clears tool output instead of summarizing,
and user messages are never cleared. The risk is summary compaction (long sessions, small windows, or
a preset change), and today the only thing carrying a rule through it is the agent choosing to write it
in its notes, which the simulated agent always does and a real one may not (an assumption the eval
states; a real-model run would test it).

## Why the harness drops it

`compact()` and `_reset()` re-pin `agent._initial_user_message(agent.task_prompt)`, and a host app that
continues a session can only do it through `run(prompt, resume=True)`, which sets `task_prompt` to the
newest prompt. So after a compaction in turn 2 only turn 2's words are pinned; turn 1 survives only in
the kept tail, the summary or the notes. evals/session.py reproduces this exactly with no harness edit.

## Proposed changes

1. `Agent.follow_up(prompt)`: append a user message to the existing history and continue the loop
   (what evals/session.py does through the resume path). evals/session.py already calls it when present.
2. A toggle, say `context.pin_user_turns` (default on once measured): compaction and reset keep every
   user turn's own text verbatim (not tool results, not harness notes), in order, ahead of the summary.
   User turns are short, so the cost is small; it removes the dependence on the summary or on the model
   taking notes. Measure with:
   `python -m evals.ablate --families rulekeep --profiles mid,strong --seeds 10 --repeats 3 --configs "full-episode_eviction-clear_old_tool_results-notes_memory|compaction_trigger=0.3,full-episode_eviction-clear_old_tool_results-notes_memory+pin_user_turns|compaction_trigger=0.3"`
   Prediction from the model: rule kept goes from about 50% to the full-preset level (97 to 100%).
3. Optional: the compaction prompt already says to keep "the task goal and constraints"; it could name
   user rules explicitly. The eval cannot measure prompt wording (the simulated summarizer ignores it),
   so that one needs a real-model run, which needs Pranjal's yes.
