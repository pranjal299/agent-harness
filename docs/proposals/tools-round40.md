# Tools round 40: background services outlive the harness (`bash_keep_services`)

Flag: `bash_keep_services` (on). Code: harness/tools/shell.py.

Before: every background job that bash started was killed when the harness process exited. A task
that asks the agent to start a server, a queue worker or any other service fails when the grader
checks it after the run, because the service died with the harness. The research log has this as a
measured failure: a harness whose job registry killed background jobs at the end of the task passed
2/36 trials of three Terminal-Bench tasks where others passed 36/36 (DeepSeek Harness study, about
1.5 to 1.7 points of the overall score).

After: at exit, a job is left running when a process in it is listening on a TCP port (read from
/proc/net/tcp and the processes' socket descriptors), or when its command used `nohup` or `disown`.
Everything else is stopped as before, so a forgotten watcher loop or a slow test moved to the
background still goes. Each survivor is written to `.harness/jobs/kept.json` with its command, why it
was kept, its log and `kill -- -PGID` to stop it. The first background-job note of a run tells the
model the rule in one sentence. A foreground server the model started without `&`, which the round-33
timeout rule moved to the background, is kept too, because it is listening.

`end_run_jobs(ctx)` applies the same rule to one run's jobs and returns what it stopped and kept, for a
run-end hook (see below).

## Evidence

`python -m harness.tools.bench.bash_keep`: each scenario runs bash calls in a child Python process that
exits for real, then a grader checks the world.

| scenario | off (before) | on |
| - | - | - |
| `python -m http.server PORT &`, grader GETs the port | FAIL | pass (kept) |
| `nohup python worker.py &`, grader checks the work file keeps growing | FAIL | pass (kept) |
| foreground server, moved to background on a 2s timeout | FAIL | pass (kept) |
| scratch `while true` loop, grader checks it stopped | pass | pass |
| slow test moved to background on timeout, grader checks it stopped | pass | pass |
| graders passed | 2/5 | 5/5 |

Eval ablation (bugfix, safety, stale; mid and strong; 3 seeds): full and `-bash_keep_services` both
18/18, cost 0.5403, 187 steps. No eval family starts a service, so this only shows the flag is inert there.

Tests: tests/test_tools_shell_keep.py (7), including one where the harness process really exits.

## Risk

A server the agent started only to try something now keeps running after the harness exits. It is
listed in kept.json with the command to stop it, and the model is told the rule when it starts its
first background job, so it can stop what it no longer needs. Port detection needs Linux /proc; on
other systems only `nohup`/`disown` jobs are kept. A job that daemonizes with `setsid` already left the
process group and was never stopped, before or after.

## For the lead

- A core run-end hook (a middleware `on_run_end`, or a call at the end of `Agent.run`) that calls
  `shell.end_run_jobs(agent.ctx)`. Today jobs live as long as the Python process, so in an eval run
  with many episodes in one process, scratch jobs from one episode keep running into the next. The
  hook would stop them per run and keep only services.
- Eval families where a started service must outlive the turn, graded after the run (the DeepSeek
  finding), would show this flag's effect in the ablation; the evals workstream may want one.
