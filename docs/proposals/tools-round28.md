# Tools round 28: keep and report background job output

Flag: `bash_job_logs` (on by default; needs `bash_background_ok`). Code: `harness/tools/shell.py`
(`_job_files`, `job_notices`). Idea source: Cursor's "dynamic context discovery" (terminal output synced to
files the agent can read), via the research log, plus the Freehand finding that fixed waits cause many polls.

## Problem
Round 23 let `server &` return at once, but the job's later output went to an unlinked temp file that nobody
could read. If the job crashed a second later, the model only saw "connection refused" and never the reason.
A careful agent had to remember to redirect to a log and then re-read the whole log on every check.

Found on the way: the job shares the file offset with the harness's copy of that file, so the harness's
`seek(0)` to read the call's output could make the job overwrite earlier output. Files are now opened in
append mode.

## Change
- Each bash call's output goes to `.harness/jobs/job_N.out` and `.err` (append mode). If no job is left
  running, both files are deleted, so a plain command leaves nothing behind and returns the same text.
- If a job is still running, the note names both files.
- On every later bash call, each tracked job that printed something new or exited adds one note: the new
  output (cleaned, last 5 lines, with a count and the file name for anything older) and "has exited" once
  it stops. A quiet running job adds nothing.

## Eval: `python3 -m harness.tools.bench.shell_jobs`
Crash after start, no redirect: crash reason reaches the model, off no / on yes; told the job exited,
off no / on yes.

Polling a build job four times:
| arm | tokens read | saw BUILD OK | told it exited |
|---|---|---|---|
| off, redirect + cat | 958 | yes | no |
| off, redirect + tail -n 5 | 172 | yes | no |
| on, plain start + sleep | 225 | yes | yes |

Honest reading: a careful `tail -n 5` agent reads about 50 fewer tokens, but it has to remember to redirect
and is never told that the job ended. Against the common `cat` habit, job logs read 4x fewer tokens.

Full suite: 273 tests, only the 2 known test_recommended failures. Efficiency check: no regressions
(no new tool, so the prompt does not grow).

## Note for the lead
No core change needed. Stopping jobs at the end of a run (round 23 proposal) still applies; the log files
stay in `.harness/jobs/` for inspection.
