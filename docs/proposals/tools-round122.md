# Tools round 122: job_poll_notes

**Problem.** An agent checking a slow outside job (render, export, build, cloud operation) gets the same "queued" or
"running, 2%" answer again and again. After three identical results the loop detector says to stop repeating and try a
different approach, and the agent then does the job's work another way. JustEvery's agent (AI Engineer Sydney, Dec 2026,
ideas log) polled a job stuck behind a 10-slot server limit 21 times, then built the pages by hand; a prompt wait rule
moved it from 1/16 to only 5/16.

**Change.** `harness/tools/jobpoll.py`, flag `job_poll_notes` (on by default). After a read-only outside tool call
(MCP or catalog, also through call_tool) that reports a job state, it compares the result with the last one for the same
tool and arguments. If the state is not finished (queued, pending, running, processing...) and the result is unchanged,
it appends: how many checks and how long unchanged, the state as a fixed word (and progress), a suggested wait before the
next check (twice the last gap, 30 s to 5 min), and not to redo the work another way. Queued jobs are said to be waiting
for a slot. After 8 unchanged checks spanning 30 minutes (both configurable) it says the job may be stuck: look at its
queue or logs or report it, still no second copy. Only results that look like jobs count: a key, the tool name or an
argument name names one (job, operation, run id, build, export, deploy, provision...) or there is a progress figure; a
result naming a person (assignee, owner, user...) is skipped. Only fixed words and numbers go in the note.

**For the lead (core, loop.py).** The note changes on every check (count and time), so the loop detector's "same
result 3 times" no longer fires on these polls. That is intended: its "try a different approach" is the advice that
led to duplicate work. If you prefer it explicit, LoopDetector could skip results that carry this note.

**Bench** (`python3 -m harness.tools.bench.job_poll`): simulated job services on a simulated clock; a simulated agent
checks every 10 s, does the work another way on a loop nudge (the observed failure), waits the suggested time on this
note, reports on "may be stuck".

| set | off | off, agent ignores loop nudges | on |
|---|---|---|---|
| dev, 6 jobs (2 never end) | 5 duplicates, 20 checks | 0 duplicates, 1,700 checks | 0 duplicates, 68 checks, finished noticed 4/4 (mean 40 s later), stuck right 2, wrong 0 |
| held-out 1, 5 jobs (1 never ends) | 5, 15 | 0, 1,030 | first run: 1 duplicate (bench bug, below), 3/5 false notes; after fixes 0, 66 checks, 4/4 (90 s), stuck 1/0, 0/5 false notes |
| held-out 2, 5 jobs (1 never ends), written before the fixes were run, run once | 5, 15 | 0, 1,150 | 0, 75 checks, 4/4 (70 s), stuck 1/0, 0/6 false notes |

Fixes after the held-out 1 run: "busy" removed from state words ("Dana is busy" was noted); job evidence required (a
service health check "running" and a ticket "in progress" were noted); stuck needs 30 minutes as well as 8 checks (a dev
job running 20 minutes was called stuck before the fix, because waits double). The held-out duplicate was a bench bug: the
call_tool scenario never loaded the deferred tool, so it only ever saw an error.
Cost of the change: the agent notices a finished job 40 to 90 s later on average, because it waits longer between checks.

**Checks.** Suite 1,128 OK; efficiency clean; 18-family ablation full vs -job_poll_notes identical (138/162, cost 25.273,
3,613 steps, 0 notes: no family polls a job); tools_catalog identical.

**Limits.** Simulated agents; how a real model reacts to the note is not measured. Bash polls (`kubectl get`, `gh run
view`) are not covered. Job evidence is a word list and will miss some jobs and catch some non-jobs.
