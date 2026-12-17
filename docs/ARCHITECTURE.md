# Architecture and workstream contract

This repo is one agent harness in which every idea is a switch, so evals can turn each idea
off and measure what it was worth. Python 3.11+, standard library only.

## Layout and owners

| Path | What it is | Owner |
|---|---|---|
| `harness/agent.py` | The agent loop: turns, tool dispatch, retries, checkpoints, middleware calls | lead (main) |
| `harness/types.py`, `harness/tokens.py` | Messages, tool calls, usage and cost, token estimate | lead |
| `harness/config.py`, `harness/recommended.py` | Flags, presets, the eval-backed recommended config | lead |
| `harness/middleware.py` | Extension points (see below) | lead |
| `harness/prompts.py` | System prompt assembly | lead (send changes as proposals) |
| `harness/models/` | Anthropic and OpenAI-compatible adapters, scripted model for tests | lead |
| `harness/context/`, `harness/cache.py` | Clearing old tool results, compaction, cache accounting, memory/notes | ws/context |
| `harness/tools/`, `harness/repair.py`, `harness/codemode.py` | File, shell and meta tools, argument repair, tool search, code mode, MCP | ws/tools |
| `harness/safety/`, `harness/permissions.py` | Permission policy, injection guard | ws/tools |
| `harness/planning/`, `harness/loop.py` | Todos, recitation, sub-agents, verification, loop detection, budgets | ws/planning |
| `evals/` | Simulated model, task families, runner, ablation suite, report | ws/evals |
| `tests/` | Unit tests; each workstream adds `tests/test_<area>_*.py` | everyone, own files only |
| `research/ideas-backlog.md` | Ideas from the research watches with status and eval result | lead |
| `docs/proposals/` | Interface change requests from workstreams | everyone |

Rule of thumb: edit only files your workstream owns. If you need a change in a lead-owned file
(a new hook, a new field, a prompt line), write `docs/proposals/<area>-<short-name>.md` with the
exact change, and the lead lands it on main. Small, obviously safe one-line hooks are fine to
include in your branch if the proposal says so; the lead may still rewrite them at merge.

## How a feature plugs in

1. Declare a flag in your package: `FLAG = register_flag("name", "one line", area="context")`.
   Defaults to on. Core flags in `config.FLAGS` stay as dataclass fields; registered ones live in
   `HarnessConfig.features`. Use `config.on(flag)` for either.
2. Put parameters in `HarnessConfig.extra["name.param"]` with a default in your code, so you
   never need to edit `config.py`.
3. Implement a `harness.middleware.Middleware` subclass and decorate it with
   `@register(FLAG)`. Hooks: `tools`, `on_start`, `before_turn`, `before_model`, `after_model`,
   `before_tool` (return a string to short-circuit), `after_tool`, `tail_notes`, `on_finish`
   (return `(False, reason)` to refuse a completion), `state`/`load_state` for checkpoints.
4. Make sure your package's `__init__.py` imports the module, because the agent imports
   `harness.context`, `harness.planning`, `harness.tools` and `harness.safety` at start.
5. Add mechanics tests with `ScriptedModel` and an eval task (or extend one) that shows when the
   feature helps and when it costs. A feature with no eval stays off in `recommended()`.

Existing features that predate the middleware live as `if cfg.flag:` branches in the loop and in
the tools. Moving them into middleware is welcome but optional; keep behaviour identical, and
the existing tests must keep passing.

## Agent loop (one turn)

```
context.manage(agent)            # ws/context: clear old results, compact near the limit
middleware.before_turn
request = build_request()         # system prompt, messages, visible tools (stable order)
middleware.before_model(request)
response = model.complete()       # retries with backoff on transient errors
middleware.after_model(response)
for each tool call:               # read-only calls in parallel; others in order
    middleware.before_tool -> execute (parse, repair, validate, run) -> postprocess
    (cap, spill, untrusted-data wrapper) -> middleware.after_tool
loop detector, then tail notes (nudges, budget warnings, plan recitation, middleware notes)
completion claims go through agent.verify(): middleware.on_finish, then the task verifier
```

## Interfaces that are stable (do not break without a proposal)

- `Model.complete(ModelRequest) -> ModelResponse`; `ModelRequest.purpose` is `act`, `compact` or `subagent`.
- `Tool(schema: ToolSchema, fn(ctx, args) -> str, read_only, deferred, latency_s)`; raise `ToolError(message, hint)` for failures the model should see.
- `Agent(model, workspace, config, verifier=, catalog=, skills=, task_hooks=, clock=)`, `Agent.run(prompt, resume=False) -> RunResult`.
- `RunResult.stats` keys are append-only; evals read them.
- Eval task interface: `evals/tasks/base.py::Task` (setup, prompt, verifier, check, catalog, skills, hooks, policy).

## Branches and merging

- `main` is the lead's. Workstream branches: `ws/evals`, `ws/context`, `ws/tools`, `ws/planning`.
- Shared repo: `/mnt/project-files/agent-harness` (main checked out). Worktrees:
  `/mnt/project-files/agent-harness-worktrees/<area>`.
- The project folder is a network mount owned by another user, so git needs
  `git config --global --add safe.directory '*'` (or `-c safe.directory=*` on each command).
  The shared repo accepts pushes to `main` from the lead only (`receive.denyCurrentBranch updateInstead`).
- Before asking for a merge: rebase on main, run `python -m unittest discover -s tests -t .`,
  and note the eval evidence in the proposal or the commit message.
- The lead merges, reruns the full tests and the ablation suite, and updates
  `research/ideas-backlog.md` and `harness/recommended.py` from the results.

## Evals in one paragraph

No API key is available in this environment, so evals use `evals/simmodel.py`: a simulated agent
that only knows what is in its context window and makes the mistakes the literature reports
(rot in long contexts, malformed arguments, bad edits, premature "done", loops, following
injections, wrong tool in big catalogs) at rates set by weak, mid and strong profiles. Tool
execution, tests, files, tokens and cache accounting are real. Each flag is judged by
leave-one-out from the full config across profiles and seeds. `evals/run_live.py` (to come)
runs the same tasks against a real model when a key is set.
