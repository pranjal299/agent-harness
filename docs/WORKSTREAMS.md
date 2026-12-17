# Workstream notes from the lead

Read docs/ARCHITECTURE.md first. This file holds the lead's current notes for each workstream:
starting points, open candidates from research/ideas-backlog.md, and what the lead expects back.
Updated each round on main.

## ws/evals (owns evals/)
On main now:
- `evals/simmodel.py`: simulated agent (weak/mid/strong profiles, context rot, failure modes, deterministic per-seed draws).
- `evals/tasks/base.py`: Task interface and helpers (`call_results`, `timeline`, `last_index`, `run_tests`, `test_cmd`).
- `evals/tasks/bugfix.py`: first family. Smoke result over 6 seeds: full config 5/6 strong, 4/6 weak; minimal config 1/6 strong, 0/6 weak.
- `evals/runner.py`: `run_episode(task_cls, seed, config, profile)`; crash wrapper that resumes from a checkpoint when `checkpointing` is on (a task sets `crash_at`).
- `evals/suite.py`: `FAMILIES`, `config_by_name` ("full", "minimal", "-flag", "+flag"). Debug with `python -m evals.trace bugfix 0 full strong`.

- `evals/run_live.py` (added by the lead): same tasks against a real model; dry run unless `--yes`; keys only from HARNESS_* variables. Tested end to end against a fake OpenAI-compatible server. Keep it working when you change the Task interface.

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

## ws/planning (owns harness/planning/, harness/loop.py)
Existing: todos and recitation, sub-agents (`planning/subagents.py`), verify gate, loop detector, budget warnings.
Candidates: pre-completion checklist and self-verification (LangChain Deep Agents), planner/evaluator split (Anthropic harness design), time budgeting. Use `on_finish` and `tail_notes` hooks rather than editing the loop.
