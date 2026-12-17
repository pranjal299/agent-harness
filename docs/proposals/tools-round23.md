# Tools round 23: bash can start a background job and come back

Switch: `bash_background_ok` (default on; needs `bash_timeout_cleanup`). File: `harness/tools/shell.py`.

## Problem
Agents start servers with `python -m http.server 8000 &` and then query them. The job inherits the
shell's stdout, so a bash tool that reads output pipes to the end waits for the whole timeout,
reports failure, and (since round 22) stops the server. Before round 22 the server survived as an
orphan, but it had lost its output pipe, so it failed its first request anyway.

## Change
With the switch on, output goes to temp files and the tool waits only for the shell. When the
shell exits but its process group still has live members, the result says so: "[background job
still running (process group N); its later output is not captured, so redirect it to a file to
read it ... Stop it with `kill -- -N`.]". The tool records these groups on the tool context and
stops any still running when the interpreter exits. stdin is now closed (`/dev/null`), so a
command that reads stdin gets end-of-file at once instead of hanging until the timeout.

## Eval (`python -m harness.tools.bench.shell_background`, real processes, 5-second timeout)

| config | step 1 succeeds | step 1 seconds | step 2 reaches server | server left running after cleanup |
|---|---|---|---|---|
| both on (default) | yes | 1.0 | yes | no |
| timeout cleanup only | no (timeout) | 5.0 | no | no |
| both off (before round 22) | no (timeout) | 5.0 | no | yes |

Round 22's bench is unchanged with both switches on (hung test named, no late writes, no
orphans). Full suite: 238 tests, only the two known `test_recommended` failures for
`apply_patch_tool`.

## Core change proposed for the lead
The agent loop has no end-of-run hook (on_finish is the finish check and does not run on errors
or step limits), so background jobs are only stopped at interpreter exit. A long-lived process
that runs many agents (an eval sweep) would keep each run's servers until it exits. Proposal: at
the end of `Agent.run`, call `harness.tools.shell.stop_background(agent.ctx.__dict__.get(
"bash_background", []))`, or add an `on_end` middleware hook that always runs and I will move
the call there.

Tests: `tests/test_tools_shell_timeouts.py` (5 new, 10 in all).
