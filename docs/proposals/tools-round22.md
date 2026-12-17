# Tools round 22: bash timeouts stop the whole command and keep what it printed

Switch: `bash_timeout_cleanup` (default on). File: `harness/tools/shell.py`.

## Problem
The bash tool used `subprocess.run(..., shell=True, timeout=...)`. On timeout Python kills only
the shell. Its children keep running: a hung test server stays up, and a child that writes files
keeps writing after the agent was told the command failed (the same "ghost effect" rounds 18-19
fixed for MCP calls). The tool also threw away everything the command had printed, so the model
could not see where it stalled. The Freehand paper in the research log found fixed timeouts and
blind retries to be a large cost (334 polls in one setting).

## Change
Each command runs in its own process group (`start_new_session=True`). On timeout the whole group
gets SIGKILL, and the error carries the last 30 lines (at most 3000 characters) of stdout and
stderr: "Command timed out after 1s and was stopped with all its child processes ... Last output
before it was stopped: ...". Commands that finish are unchanged, including background daemons
they start: nothing is killed on a normal exit.

## Eval (`python -m harness.tools.bench.shell_timeouts`, real processes, 1-second timeout)

| config | timeout result names the hung test | file written after timeout | orphans left | seconds to return |
|---|---|---|---|---|
| bash_timeout_cleanup on | yes | no | 0 | 1.0 |
| bash_timeout_cleanup off | no | yes | 1 | 1.0 |

No cost in time; normal command output is byte-identical (tested). Full suite: 233 tests, only
the two known `test_recommended` failures for `apply_patch_tool` (see
tools-rounds16-19-for-lead.md).

## Trade-off
A daemon that the timed-out command started in the background is now stopped too; before, it
survived. That is the safer default, since the agent was told the command failed.

## Next candidate (not built)
A command that starts a background job without redirecting its output (`server &`) keeps the
output pipe open, so the tool waits for the full timeout even though the shell has exited. Codex
and Claude Code offer a separate background-job tool for this. It would need a new tool and an
eval with a slow server, so I left it for a later round.

Tests: `tests/test_tools_shell_timeouts.py` (5).
