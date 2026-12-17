# Tools round 62: restart a crashed stdio MCP server (`mcp_restart_crashed`)

## Before / after

Before: when a stdio MCP server died (out of memory, a segfault, a bad input), every later call to its tools
failed with "server is not running" for the rest of the session. The agent lost those tools.

After: the client notices the server is gone and starts it again, at most `mcp_restart_crashed.max` (3) times.
What happens to the call depends on when the server died:

- Died between calls: it is restarted before the next call, and the result carries a one-line note with the exit
  code and the end of stderr.
- Died during a call to a tool that only reads, or is marked idempotent by a trusted server: the call is sent
  again once, with a note saying so.
- Died during any other call: the call is not sent again. The error says the call may or may not have taken
  effect and asks the agent to check the state it changes before sending it again. The server is restarted, so
  the next call works.
- Crash loop: after the limit, the tools say the server was not restarted again and why (exit code, stderr).

HTTP servers are untouched. The flag is on by default and does nothing until a server dies.

## Files

- harness/tools/mcp.py: `restart_on_crash`, `max_restarts`, `dead()`, `_try_restart()`, `call_tool(retry_safe=)`;
  the read loop ignores a replaced process. Counters: restarts, crash_retries, crash_unsure.
- harness/tools/mcp_config.py: flag `mcp_restart_crashed`, extra `mcp_restart_crashed.max`; MCP tools pass
  `retry_safe` from the same rule the annotation policy uses (read-only, or idempotent from a trusted server).
- tests/fixtures/fake_mcp_crashy.py, tests/test_tools_mcp_restart.py (6 tests).
- harness/tools/bench/mcp_crash.py.

## Evals

Bench (`python -m harness.tools.bench.mcp_crash`): real loader, real subprocess, 8 crash scenarios x 8 planned
calls, 32 writes in all.

| arm | writes landed once | lost | written twice | tool calls | restarts |
|---|---|---|---|---|---|
| naive agent, restart off | 17 | 15 | 0 | 100 | 0 |
| naive agent, restart on | 27 | 3 | 2 | 72 | 10 |
| careful agent, restart off | 17 | 15 | 0 | 100 | 0 |
| careful agent, restart on | 29 | 3 | 0 | 72 | 10 |

The 3 lost writes are the crash loop, where nothing can help. The 2 duplicates come from the naive agent resending
a write after being told it may already have happened; an agent that reads the note and checks has none. The
harness itself never resends a write.

Ablation (bugfix, safety, stale, tools_catalog; mid and strong; 3 seeds): full 23/24, cost 0.6857, 229 steps;
without the flag identical. No eval family crashes a server, so this only shows the flag costs nothing when idle.

Limits: a server that exits just as a call is sent looks like a crash during the call, so a write gets the
"may or may not" answer even when the server never read it. That is the safe side. The bench's agents are
scripted; how often a real model checks before resending is untested.
