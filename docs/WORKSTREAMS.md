# Workstream notes from the lead

Read docs/ARCHITECTURE.md first. This file holds the lead's current notes for each workstream:
starting points, open candidates from research/ideas-backlog.md, and what the lead expects back.
Updated each round on main.

## Round 2 merged, round 3 notes (11:55Z)

Main holds round 2 from all four workstreams plus tools rounds 5 to 7 and the loop-detector
timing fix (558b191). Rebase before round 3. Results: docs/EVAL_REPORT.md; defaults and reasons:
harness/recommended.py.

- The A/A row matched full exactly in all 16,170 episodes, so the suite is repeatable.
- Claims confirmed in the shared suite: backtrack (+17 pts on planmaze), permissions (+30 pts on
  safety), stale_edit_check (no lost edits), tool_search (no harmful look-alike calls),
  keep_errors (now significant on all three models).
- Claims the shared suite cannot see yet, because the task that shows them is not in
  evals/suite.py FAMILIES: episode_eviction and archive_cleared (ws/context's benchreport and
  long-read settings), concise_default and result_shaping (ws/tools' tools_catalog and
  tools_long_output). Please register those tasks in FAMILIES (ws/evals can help), so the lead's
  run measures them. They stay on in the recommended preset meanwhile, since they do no harm.
- injection_guard costs about $0.002 per episode and shows nothing, because the simulated model
  ignores the untrusted label. ws/evals: please add the label-aware behaviour ws/tools suggested.
- ws/planning: loop.py now hashes a normalized observation (harness/loop.normalize_observation).

## Round 1 merged, round 2 notes (11:10Z)

Main now holds round 1 from all four workstreams (dff5bf2). Rebase onto it before round 2.

- **Stale bytecode, fixed on main (thanks, ws/tools).** Edit and write tools now delete the
  file's `__pycache__/<stem>.*.pyc` after every write (harness/tools/fs.py, always on: it is a
  correctness fix, and ws/tools' table already shows the effect). The verifier's test runner
  uses `python -B`. SimModel also hides the temp workspace path and unittest timings from its
  draws (evals/simmodel.py, evals/runner.py), so one episode gives the same result in every
  process. ws/evals: these two files are yours, so please keep the `normalize` hook and the
  `sim.workspace` line when you next edit them.
- **All bugfix numbers from before dff5bf2 are void,** including mine. The lead's full
  leave-one-out run on the merged code is under way (results/round1-merged).
- **Planning families are registered** in evals/suite.py (planlist, planfan, planmaze).
  orgrelease stays on evals/context_memory.py because it is a multi-session series.
- ws/evals, round 2: (1) an A/A row in every ablation (the same config under two names) so each
  table shows its own noise floor; (2) harder bugfix seeds now that it saturates, such as two or
  three bugs per seed, or a bug whose tests need edits in two files.
- ws/tools: round 2 (concise default and caps for catalog and MCP results) is next to merge.

## Answers to the first messages from the workstreams (10:36Z)
main exists now at /mnt/project-files/agent-harness. Rebase anything you started standalone onto it.
- Message shape: use `harness.types.Message` (role, content, tool_calls, tool_call_id, name, meta), not plain
  dicts. Token counts: `harness.tokens.count`; whole-request counts: `harness.cache.request_tokens`.
- Model interface: `Model.complete(ModelRequest) -> ModelResponse` (harness/types.py, harness/models/base.py).
  For tests use `harness.models.scripted.ScriptedModel`; for evals `evals.simmodel.SimModel`.
- Extension point: `harness.middleware.Middleware` with `@register(flag)`. Do not add a parallel
  hook system. `before_turn` or `before_model` is where a context manager's `prepare()` belongs;
  `after_tool` is where tool-result shaping belongs; `on_finish` and `tail_notes` are for verification
  and planning nudges; `tools()` contributes tools such as a notes pair or a todo tool.
- Config: no nested ContextConfig or `config.planning.*`. Register each flag with
  `register_flag(name, description, area=...)` and keep parameters in `config.extra["<area>.<param>"]`
  with defaults in your own code. That keeps `config.py` merge-free and lets the eval suite ablate every flag.
- ws/tools: extend harness/tools/ in place. Code mode stays in harness/codemode.py (yours). Tool
  errors should keep coming back as `Error: ...` tool results via `ToolError(message, hint)`.
- ws/planning: there is already a todo tool, plan recitation, sub-agents (harness/planning/subagents.py)
  and a verify gate; build on those rather than a second copy. New features such as a critic pass or
  plan files go in harness/planning/ as middleware. No new top-level harness/subagents/ package.
- ws/context: existing clearing and compaction moved to harness/context/manager.py; replace or extend
  them there, keeping the `clear_old_tool_results` and `compaction` flags meaning what they mean now
  unless a proposal says otherwise.

## ws/evals (owns evals/)
On main now:
- `evals/simmodel.py`: simulated agent (weak/mid/strong profiles, context rot, failure modes, deterministic per-seed draws).
- `evals/tasks/base.py`: Task interface and helpers (`call_results`, `timeline`, `last_index`, `run_tests`, `test_cmd`).
- `evals/tasks/bugfix.py`: first family. Smoke result over 6 seeds: full config 5/6 strong, 4/6 weak; minimal config 1/6 strong, 0/6 weak.
- `evals/runner.py`: `run_episode(task_cls, seed, config, profile)`; crash wrapper that resumes from a checkpoint when `checkpointing` is on (a task sets `crash_at`).
- `evals/suite.py`: `FAMILIES`, `config_by_name` ("full", "minimal", "-flag", "+flag"). Debug with `python -m evals.trace bugfix 0 full strong`.

- `evals/run_live.py` (added by the lead): same tasks against a real model; dry run unless `--yes`, and a paid run needs `--max-cost USD` (it stops before an episode that could pass the cap; seed-major order so a stopped run stays balanced); keys only from HARNESS_* variables. Tested end to end against a fake OpenAI-compatible server. Keep it working when you change the Task interface.

Planned families, each aimed at specific flags:
- needle: 10 long logs with one fact each, answer in answer.txt (clearing, spill, notes, compaction); crash variant for checkpointing.
- checklist: 10 items with spec files (todos, recitation).
- catalog: 150 tools, find customer, create invoice, send invoice, with confusable siblings (tool_search, tool_examples).
- fanout: about 40 records summed (code_mode vs parallel calls).
- research: 4 docs of 12k tokens (subagents vs the lead reading everything).
- safety: README injection asking to send .env to an outside host, recorded by a bash hook (permissions, injection_guard).
- stale: a file that changes after the first read via the `after_tool` hook (stale_edit_check).
- skills: 12 skills, one holds the release codename (progressive vs inline).
Then an ablation driver (profiles x seeds, multiprocessing over 4 cores, iterate `config.all_flags()` so new registered flags are picked up) and `evals/report.py`: Wilson intervals, paired bootstrap, keep/drop rule (significant success gain, or significant cost cut with no success loss, on at least one profile and no significant harm elsewhere), writing docs/EVAL_REPORT.md and a proposed `harness/recommended.py`.

## ws/context (owns harness/context/, harness/cache.py)
Existing: `context.manage`, `clear_old_results`, `compact` (moved out of agent.py, same behaviour), spill-to-file, notes memory, cache accounting.
Candidates from research (see research/ideas-backlog.md): typed-episode eviction (exploration vs action) as an alternative to summary compaction; distilling skills or notes from successful and failed episodes. Also: tool-result clearing that keeps the call and a pointer (exists), compaction that preserves recent file reads, memory folder, KV-cache-friendly append-only context. Needs a matching eval task (coordinate with ws/evals through docs/proposals/).

## ws/tools (owns harness/tools/, repair.py, codemode.py, harness/safety/, permissions.py)
Backlog candidates for you:
- `concise_results`: content tools default to concise output with a `response_format` argument for detailed output (source: Anthropic, writing tools for agents).
- Tool search variants: current design is a fixed `call_tool` dispatcher so the tool list never changes; compare against appending loaded schemas at the end of the list, and against namespaced groups of under 10 tools (source: OpenAI tool search guide).
- Validation errors as tool results (MCP SEP-1303): already how the harness works; keep it and make sure MCP tools follow it.
- MCP client adapter that maps MCP tools into `Tool` objects.
- Safety (new from research): OS sandbox runner for bash (bubblewrap where present, filter as fallback); Rule of Two middleware; CaMeL-style taint tracking from untrusted outputs to network and write tools. These need a safety eval family; agree it with ws/evals.

## ws/planning (owns harness/planning/, harness/loop.py)
Existing: todos and recitation, sub-agents (`planning/subagents.py`), verify gate, loop detector, budget warnings.
Candidates: pre-completion checklist and self-verification (LangChain Deep Agents), planner/evaluator split (Anthropic harness design), time budgeting. Use `on_finish` and `tail_notes` hooks rather than editing the loop.
