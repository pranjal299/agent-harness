# Context round 49: relevance-ranked memory recall (lead round 34 candidate)

Idea (Stefania Druga, Sakana AI, AIE 2026): rank stored memories by relevance to the current task instead of
most recent first.

## Where order matters in this harness
- memory_folder's index (system prompt): every file, alphabetical, first line each, capped at 3,000 characters.
  Order only decides what is cut when the cap is reached.
- memory_journal: the last 8 session entries, newest first. Order decides which entries survive.
- Within the cap, the simulated model reads the whole index; order does not change what it sees.

## Measured: the memory eval never reaches either cap
orgrelease series (4 sessions, one shared memory folder), memory_folder + memory_journal, seeds 1700-1711,
3 profiles (36 series): at most 2 files in the folder, index at most 193 of 3,000 characters, journal at most
5 of 8 entries. So relevance ranking would change nothing measurable here; memory_folder is also off in the preset.

## Not built
Code with no eval behind it is not worth carrying. It becomes testable with a long-series variant (about 20
sessions over several kinds of task, so the journal and the index overflow and the useful entry is old).
That is an eval task for ws/evals; parked until then.
