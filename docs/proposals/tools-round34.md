# Tools round 34: a bare sleep ends when a background job exits (flag `bash_sleep_wakes`, on)

**Idea** (ideas log: OpenCode 2.3 "wake on exit" for moved shell jobs; FireFlash "no sleep polling" rule,
-16% cost, AI-written roundup, unverified). After round 33 the model is told to wait for a moved job, and a
model that guesses `sleep 20` for a job that ends in 7s wastes 13s; one that polls with short sleeps wastes turns.

**What it does** (`harness/tools/shell.py`, needs job logs and background support)
- When the whole command is `sleep N` and bash-started background jobs are still running, the harness waits
  itself, checking every 0.1s, and stops as soon as one of them exits. The reply says how long it slept and why
  it stopped, followed by the usual job notes (new output, exit code).
- The wait is capped by the call's timeout, where a real sleep would have been stopped anyway.
- Anything else (`sleep 2 && make`, a sleep with no jobs running) runs as before.
- The round 33 note now suggests `sleep 60` ("it ends as soon as the job exits").

**Bench** (`python -m harness.tools.bench.bash_wake`; a 7s test run started with a 2s timeout, so it is moved)

| job | waiting habit | bash_sleep_wakes | seconds until the outcome was known | waiting calls |
|---|---|---|---|---|
| 7s test run | sleep 20 | off | 22.1 | 1 |
| 7s test run | sleep 20 | on | 7.1 | 1 |
| 7s test run | sleep 2 polls | off | 8.1 | 3 |
| 7s test run | sleep 2 polls | on | 7.0 | 3 |
| hung command | sleep 5 | off | never | 1 |
| hung command | sleep 5 | on | never | 1 |

Long sleeps stop wasting time (22.1s to 7.1s). Short polls gain little, since each poll ends before the job does;
the gain there comes from the note steering the model to one long sleep instead of many short ones, which needs a
real model to measure. A job that never exits gets no help, and no harm.

**Ablation** (bugfix, safety, stale; mid and strong; 3 seeds): identical, 18/18, same cost and steps; no eval
sleeps while a job runs.

Tests: `tests/test_tools_shell_wake.py` (7). Full suite 345 OK; efficiency check: no regressions.
