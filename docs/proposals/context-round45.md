# Context round 45: does the first message keep growing over repeated compactions?

Lead round 30 candidate (Pi issue: iterative summaries grow without merge rules): check growth over repeated
compactions.

## Method
/tmp driver (copied to agent-harness-results/context-round45/grow.py): longread, needle, rulekeep, 3 profiles;
a reference run, then the same seed with 1, 2, 4 or 6 forced compactions spread evenly over its steps. After each
compaction: tokens of the rebuilt first message and of the summary, and facts kept (fact patterns visible before
vs after). Seeds 1200-1209 to explore, 1300-1319 held out; heldvalue on 1300-1319 as well.

## What grows
Preset, seeds 1200-1209, six compactions: summary 28 -> 108 tokens, first message 328 -> 709, facts kept 99-100%
at every compaction. anchored_compaction (off in the preset) grows faster, summary 28 -> 280, as it appends.
The summary grows only as facts accumulate (SimModel summaries list facts; a live model's paraphrase drift
cannot be judged here). The first message grew about 60 tokens per compaction beyond the summary.

The cause: every rebuild path (summary, rule, reset, observe) starts from `userturns.opening()`, which re-ran the
core's `_initial_user_message`. With notes_memory on, that appends the CURRENT notes file fenced as
`<notes-from-earlier-sessions>`, and the rebuild then appends the same notes again as "Your notes:". So each
compaction carried the notes twice: once mislabelled (they were written this session) and unannotated, so a note
held_value_check marks as stale also appeared without the mark.

## Fix (no flag: a bug in ws/context's rebuild)
`opening()` builds the opening with notes_memory off; "Your notes:" (all four paths append it under the same
condition) carries the notes once, annotated. Notes truly from earlier sessions are in the same file, so nothing
is lost. The session's own first message is untouched. tests/test_rebuild_notes_once.py (3; all fail on the old code).

## Held out, preset before vs after (same seeds, 1300-1319)
| | old | new |
|---|---|---|
| first message after compaction #1 / #6 (k=6) | 331 / 717 | 294 / 588 tokens |
| longread+needle+rulekeep solved, k=0/1/2/4/6 | 179/178/171/171/171 of 180 | same; W/L 1/1 |
| cost per run, k=1/2/4/6 | | -0.3/-0.3/-0.4/-0.8% |
| heldvalue solved, k=0/1/2/4/6 | 50/55/53/49/52 of 60 | same; cost k=4/6 -0.6/-0.7% |

Natural runs do not compact, so the main gate is unchanged: per solved task 28.7 steps, $0.1847, as on main
(context-round45/gate-aa.json is the new code against itself; it reproduces main's numbers).
