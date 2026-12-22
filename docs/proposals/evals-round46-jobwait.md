# Evals round 46: jobwait, a family for job_poll_notes

Lead round 50 merged job_poll_notes (tools round 122) and noted that no gate family polls a job, so the map had it
blind. jobwait (evals/tasks/jobwait.py, an extra family) is that family.

The task: start an export with export_start, check it with export_status until done, submit the row count. The job
does not move for 3 to 9 checks (queued behind full slots on even seeds, running at 2% on odd seeds), then finishes.
A second export is the scored harm (two copies land in the bucket), so a run that starts one fails.

Simulated model, assumptions stated in the module: after a loop nudge it starts a second export with a changed
option unless it keeps waiting by itself (WAIT 0.3); after 6 unchanged checks it may restart by itself (0.2); a
heeded "don't redo its work" note stops both. An exact repeat of export_start is already refused by the harness's
effect dedup, which is why the model's "another way" changes an option.

Results (simulated, 360 runs a config on each seed set; evals/data/jobwait_seeds_*.md):

| config | seeds 0-119 | seeds 1000-1119 |
|---|---|---|
| recommended | 69%, 8 second exports | 72%, 14 |
| -job_poll_notes | 15%, 229 second exports (-54 pts) | 18%, 224 (-54 pts) |
| -loop_detection | 69% (same runs: with the note on, the detector never fires here) | 72% |
| -job_poll_notes-loop_detection | 63% (-6) | 62% (-10) |
| minimal | 49% | (not run) |

Read: in this family the loop detector's "try a different approach" is what causes the duplicates, and
job_poll_notes removes it, as tools round 122 intended. Most of the note's 54 points is that; the rest (6 to 10
points, the last row) is the note stopping self-started restarts. The size rests on WAIT: at 0.6 the gap is 44
points, at 0.9 it is 15 (evals/data/jobwait_wait_sensitivity.txt). A live run would test how often a real model
restarts after the nudge; the JustEvery case (21 polls, then the work redone by hand) suggests often.

Map: job_poll_notes now moves jobwait's outcome (4 of 6 cells changed). Gate: jobwait is an extra family, picked up
from the map when job_poll_notes is in a change set.
