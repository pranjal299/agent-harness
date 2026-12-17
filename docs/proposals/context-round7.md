# Context round 7: the harness keeps a journal of commands that worked (`memory_journal`)

## The idea
The memory folder (round 2) only helps when the model remembers to save a lesson before it finishes. Research
on skills distilled from labelled traces says what worked in past runs is worth more than raw history. A
harness-only version needs no extra model call: with `memory_folder` and the new `memory_journal` flag on, at
each finish attempt the harness writes `journal.md` in the memory folder with the state-changing shell commands
that succeeded this session, under the task's first line.

- Only commands that exited 0 and were not look-only (`cat`, `ls`, `grep`, `git status`, ...) are kept, up to
  3 per session and 8 sessions, newest last, within the memory file cap.
- Commands that mention a token, password, secret, API key or authorization are never written.
- The file's first line says the entries are auto-recorded and may be stale, and names the last 3 tasks, so
  the memory index tells the next session what the journal covers.
- A rejected finish followed by more work replaces this session's entry, so the journal ends with what had
  worked by the last attempt. Errors while writing never block the finish.

Code: `harness/context/memory.py` (`MemoryFolder.on_finish`, `_journal`). Tests: `MemoryJournalTest` (3 new,
105 total pass).

## Results (orgrelease series: 4 sessions in 4 new repos, one shared memory folder; 40 series per profile;
raw: agent-harness-results/context-round7-results.json)

Series cost, paired by seed:

| profile | memory folder vs full | + journal vs full | journal vs memory folder alone | noindex: journal vs folder alone |
|---|---|---|---|---|
| weak   | -11% | -17% | -8% [-13, -3] | -9% [-15, -4] |
| mid    | -18% | -21% | -6% [-11, 0]  | -6% [-12, -1] |
| strong | -25% | -24% | +0% [-2, +2]  | -1% [-4, +2]  |

Success is 100% in every arm. Steps per session, weak: session 2 falls from 9.0 to 6.3 and session 3 from 5.1
to 4.7. Session 4, where the org changed the release channel, rises from 13.1 to 13.9 steps, because the
journal is one more place holding the old command.

## How far to trust this
The size of the gain follows the eval's stated assumption about how often a model finishes without saving
a lesson (30% weak, 15% mid, 5% strong). The journal fills exactly that gap, so the result shows the
mechanism works and costs nothing when the model does save; it does not measure how often real models
forget. A live-model run of the series would settle that.

## Recommendation
Turn `memory_journal` on wherever `memory_folder` is on. It is free when the model saves its own lessons, and
it saves 6 to 9% of series cost when it doesn't. Both stay off by default until a memory directory is
configured.
