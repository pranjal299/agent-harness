# Tools round 33: timed-out bash commands move to the background (flag `bash_timeout_background`, on)

**Idea** (ideas log: OpenCode 2.3, "timed-out shell commands move to background with output file and wake on
exit"; Freehand: a fixed short timeout caused hundreds of polls and reruns). When a command passes its timeout,
killing it throws away the work, and the usual next step is to run it again with a longer timeout.

**What it does** (`harness/tools/shell.py`, needs `bash_job_logs` from round 28)
- On timeout the command is not killed. It becomes background job N, its output so far is shown, and the note
  says where its output keeps going, how to wait (`sleep 20` or other work) and how to stop it.
- Later bash calls report its new output and, once it ends, its exit code (the harness owns that shell, so the
  code is known; plain background jobs from round 28 only say they exited).
- At most `bash_timeout_background.max_jobs` (default 2) moved jobs run at once; past that a timeout kills as
  before, so hung commands cannot pile up. Moved jobs are stopped at exit like other background jobs, and their
  shells are reaped.
- With the flag off (or job logs off) the round 22 kill path is unchanged. Round 22's tests and bench now pin
  that path explicitly.

**Bench** (`python -m harness.tools.bench.bash_timeout_bg`; a scripted agent that reacts to what it sees,
2s timeout; timed out: rerun once with timeout 10; moved: `sleep 2` until it exits, at most 3 waits, then kill)

| command | timeout handling | test run started | wall time | bash calls | agent learned the result |
|---|---|---|---|---|---|
| 4s test run, passes | kill | 2 | 6.1s | 3 | yes |
| 4s test run, passes | move to background | 1 | 4.0s | 3 | yes |
| 4s test run, fails | kill | 2 | 6.0s | 3 | yes |
| 4s test run, fails | move to background | 1 | 4.0s | 3 | yes |
| hung command | kill | 2 | 12.0s | 3 | - |
| hung command | move to background | 1 | 8.1s | 6 | - |

No job was left running at the end in any arm. The cost shows on the hung command: three more model turns
spent waiting before the agent stops it (time was still lower, because the kill arm's rerun waited 10s).

**Ablation** (bugfix, safety, stale; mid and strong; 3 seeds): 18/18 both ways, identical cost and steps; no
eval command hits its timeout, so the flag never fired. The deciding test is a real model on slow test suites:
does it wait sensibly instead of finishing with the job still running? Until then the evidence is this bench.

**Risk**: a moved command keeps changing files while the agent works. The note says so by naming the job, and
the cap keeps it to two. If the lead prefers the old behaviour, add the flag to `RECOMMENDED_OFF`.

Tests: `tests/test_tools_shell_timeout_bg.py` (5) plus one in `test_tools_bash_clean.py`. Full suite 338 OK;
efficiency check: no regressions.
