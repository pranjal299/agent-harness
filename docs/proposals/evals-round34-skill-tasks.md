# Evals round 34: both skill tasks in the suite, and keep_last rechecked on today's preset

Simulated runs only. Baseline is main after lead round 35 (load_skill kept from clearing, evict_keep_reused on).

## Name clash fixed
ws/context's task on main (evals/tasks/longread.py, family "skillproc") and the evals round 32 task had the same
family name. The evals task is now `skillrelease` (evals/tasks/skillrelease.py); its seed stream is unchanged, so
round 32-33 data still reproduce. Per the lead's round 34 ask, ws/context's `skillproc` is now registered in
EXTRA_FAMILIES too, so skill-clearing regressions show in the gate. Both stay outside the main FAMILIES list.

## keep_last 4 vs 20 on today's preset (evals/data/skill_tasks_keep_last_round34.md)
- skillproc (ws/context): 85-87 of 90 either way; keep_last=20 adds nothing and costs 19% more a run.
- skillrelease (evals): 3-5 of 90 at keep_last=4, 39-45 of 90 at 20, cost flat. evict_keep_reused does not help it:
  each change file is used once, at write time, so it is never "reused".

## What it means
The two tasks differ in where the needed facts live. In skillproc they are in the skill, which the preset now keeps.
In skillrelease they are spread over 16 files read before the write, and only a larger keep window (or notes, which
the sim profiles never take) keeps them. Round 33's case for keep_last=20 stands, with one more cost data point
(+19% on skillproc). A real-model run on skillrelease would show whether a model takes notes before clearing; it
needs Pranjal's yes.

## Note after lead round 36
- Lead round 36 made clear_keep_last=20 the preset, so "preset" in the table above means the round 35 preset
  (keep_last=4). Today's preset matches the "keep 20" column.
- Which task the name "skillproc" meant in the lead's notes: rounds 34-35 (88/90, 24 -> 81 of 90) are ws/context's task
  in evals/tasks/longread.py; round 36 (+18 points, keep_last) is the evals task, now called skillrelease. From this
  commit on, EXTRA_FAMILIES["skillproc"] is ws/context's task and EXTRA_FAMILIES["skillrelease"] is the evals task, so
  a gate run after merge reads skillproc differently from round 36's.
