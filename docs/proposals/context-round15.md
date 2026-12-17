# Context round 15: a context-use target and staged checkpoints (research log)

## ~40% context-use target (Dex Horthy talk)
Sweep of `compaction_trigger` (share of the window at which we compact; default 0.75) on the recommended preset,
15 suite families x 20 seeds, via `evals/thinking_binding.py` (results in agent-harness-results/context-round15/):

| profile | 0.75 (default) | 0.6 | 0.4 |
|---|---|---|---|
| weak (64k window) | 246 successes, $57.13 | identical | 246, $56.71 (-0.7%) |
| mid (128k) | 290, $48.82 | identical | identical |

Clearing at 30k and eviction at 8k already keep every episode well under 40% of the window, so compaction almost
never fires and the target changes nothing. No change. The target would matter for a harness without clearing,
or on tasks long enough to outgrow clearing; queued run C2 is the place to look at that.

## Staged checkpoints at ~20/45/70% of the budget (MiMo Code)
A separate writer keeps an 11-field checkpoint file and a new window is rebuilt from files. Our nearest pieces
are `notes_memory` (the agent's own notes) and `context_reset` (rebuild from notes, todos and a call log, kept
since round 8). What MiMo adds is a harness-driven writer on a schedule. The simulator cannot judge it: its
summary calls ignore the prompt, so checkpoint quality is not modelled, and compaction rarely fires on the suite.
Not built. If C2 shows `context_reset` helping on a small-window real model, a scheduled checkpoint writer is the
next arm to add to that run.
