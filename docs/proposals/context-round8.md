# Context round 8: discard instead of summarize (`context_reset`), and a finding about the clearing trigger

## The idea
Kimi K2.5 reports that when context fills, throwing the history away and restarting from the task beat
summarizing it (BrowseComp 60.6 to 74.9). `context_reset` replaces the model summary in `compact()` with a
reset: no summary call; the new context holds the task, a note that earlier context was discarded, a
mechanical one-line-per-call log of what was called and whether it worked (outputs not repeated; switch it off
with `context.reset_log = False`), the todo list, the notes file verbatim and the recent tail.

Code: `action_log` and `_reset` in `harness/context/manager.py`. Tests: `ContextResetTest` (4 new).

## Results (40 seeds per arm; clearing moved to 100k so that compaction can fire; raw:
agent-harness-results/context-round8-results.json)

Compaction fired in only one regime: the weak model (64k window) on longread with clear_before_compact off.

| weak longread, clear@100k, clear_before_compact off | success | cost vs full |
|---|---|---|
| model summary (today) | 25.0% | +66% |
| context_reset | 35.0% (+10) | +41% |
| context_reset without the action log | 35.0% | +39% |

Everywhere else (needle, benchreport, mid and strong, and every arm with clear_before_compact on) compaction
did not fire, and the reset arms are identical to their baselines. With clear_before_compact on, which is the
default, clearing has always freed enough room before a summary was needed.

How far to trust this: the simulated model drops each fact from a summary with a set chance (25% weak) and
does not read the action log at all, so the eval shows that a reset keeps notes exactly and saves the summary
call. It cannot show whether the log helps or whether real summaries keep things notes miss.

## Recommendation
Keep `context_reset` off for now and add it to the next live-model run (evals/run_live.py) on a long task
where compaction fires. It never did worse here and it is cheaper, but the evidence comes from the one weak
regime.

## Finding for the lead: the 30k clearing trigger costs accuracy on benchreport
`clear@100k` versus `full` (clearing at 30k, the core default):

| family | weak | mid | strong |
|---|---|---|---|
| benchreport success | 12.5 to 32.5 (+20) | 62.5 to 95 (+32) | 80 to 97.5 (+18) |
| benchreport cost | +15% | +11% | +11% |
| longread success | 67.5 to 67.5 | 92.5 to 95 | 97.5 to 97.5 |
| longread cost | +16% | +28% | +26% |
| needle | identical | identical | identical |

On benchreport the agent needs all 24 tuning values when it writes the config; at 30k the early docs are
cleared, and a model that does not re-read a cleared doc writes a wrong value (tuning part right in 28 of 40
mid runs at 30k, 39 of 40 at 100k). The size of the drop rests on the simulated chance that a model guesses
instead of re-reading. Next round tests a trigger tied to the window (for example half the window) and
whether eviction plus a later trigger keeps both the accuracy and the savings.
