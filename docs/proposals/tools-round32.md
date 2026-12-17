# Tools round 32: MCP Tasks extension (flag `mcp_tasks`, on)

**Idea** (ideas log: MCP SEP-2663, Tasks extension, Final): a server may answer a long `tools/call` with a task
handle (`resultType: "task"`) instead of holding the request open. The client polls `tasks/get` at the server's
`pollIntervalMs` until the task is completed, failed, cancelled or needs input, and should persist task ids so a
restart can resume polling.

**What it does** (`harness/tools/mcp.py`, flag in `mcp_config.py`)
- Each tools/call offers `io.modelcontextprotocol/tasks` in the per-request client capabilities. Servers that
  do not know the extension ignore it, so ordinary calls are unchanged.
- A task handle is polled to its end and the model gets the final result as before. Poll interval follows the
  server, clamped to 0.05–10s. `failed` becomes an error with the server's message; `cancelled` says so.
- `input_required` (elicitation or sampling): the harness cannot answer, so it cancels the task and tells the
  model what the server asked.
- Past `ttlMs` the task is treated as lost. Past `mcp.max_call_s` (default 300s) the client stops and, with
  `mcp_cancel_on_timeout`, sends `tasks/cancel`.
- Task ids go to `.harness/mcp-tasks.json` while the call runs, keyed by a hash of server, tool and arguments
  (no argument values on disk). A restarted run that makes the same call polls the stored task instead of
  starting the job again. A stored task the server no longer knows is reported, not re-sent; the next call
  starts fresh. A task handle from a server when the client did not offer tasks is an error.

**Bench** (`python -m harness.tools.bench.mcp_tasks`, stdio fake server, effects file counts real runs)

| scenario | mcp_tasks | model got the result | times the job ran | wall time | status polls |
|---|---|---|---|---|---|
| long job (2s, timeout 1s) | off | no | 1 | 1.1s | 0 |
| long job | on | yes | 1 | 2.0s | 10 |
| restart mid-job, same call again | off | yes | 2 | 1.1s | 0 |
| restart | on | yes | 1 | 1.0s | 6 |
| short job (0.1s) | off | yes | 1 | 0.1s | 0 |
| short job | on | yes | 1 | 0.2s | 1 |

With the flag off, the long job still ran on the server while the model was told it timed out, which is the
case that leads to a second, unwanted run. On, the restart polls the first task, so the job runs once. The cost
is one poll interval of extra latency on a quick job that the server chose to run as a task (0.1s here, with a
200ms interval), and one small request per poll.

**Limits**: the call still blocks the turn while it polls (the spec allows this: clients may drive the polling
inside a fixed-shape `tools/call`). Handing the model a handle to check later is a possible next step, but it
needs a model-level eval. The resume works when the server outlives the harness (HTTP servers); a stdio server
dies with the harness, and then the stored task is reported as lost, not re-sent. The ablation was not rerun:
no eval family uses a task-capable server.

**For the lead**: nothing to change in core. A later round could wire stored-task resume into the
checkpoint resume path, so `--resume` reports in-flight tasks.

Tests: `tests/test_tools_mcp_tasks.py` (9). Full suite 332 OK; efficiency check: no regressions.
