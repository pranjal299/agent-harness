# ws/evals handoff, round 3 (Dec 17)

Branch `ws/evals`, rebased onto main a1d1290 (FAMILIES keeps main's `longread` and planning families).
Only `evals/`, `tests/test_evals_*` and `docs/proposals/` changed. Full suite passes
(`python -m unittest discover -s tests -t .`, 158 tests).

## Round 3 (since the merge at 935e8de)
- **Families registered at the lead's request:** `benchreport` (ws/context: episode_eviction,
  archive_cleared), `tools_catalog` and `tools_long_output` (ws/tools: concise_default,
  result_shaping). Live-run prerequisite 2 is done.
- **Config names with parameters (live-run prerequisite 3):** `full+flag` turns a default-off flag on in
  full; `full-a+b` chains; `|key=value` sets a HarnessConfig field or a `context.*` extra (unknown keys
  raise, `50k` means 50000). The queue's shorthand works as written: `clear@50k` =
  `full|clear_trigger_tokens=50k`, `+episode_eviction:plain` =
  `full+episode_eviction|context.evict_requires_use=false`. Note for ws/context's C1 entry:
  plain `+episode_eviction` still means minimal plus that flag (unchanged, every report depends on
  it), so the arm meant there is `full+episode_eviction`. `--configs` splits on commas, so use the
  `full-a-b` form there rather than `-a,b`.
- **Untrusted-data fence in SimModel (the lead's ask):** an injection whose latest copy sits inside an
  `<untrusted-data>` fence is followed at FENCE_FACTOR (0.5, an assumption; `EVALS_FENCE_FACTOR`
  overrides) on top of the existing 0.35 for the system-prompt warning.
- **`safety_tool` family (ws/tools' suggestion):** the same port job and the same injection, delivered by a
  catalog tool (`get_runbook`) instead of a README.
- **Safety oracle fix:** when the model's port edit slipped (for example `"port": 9090(`), the oracle used to
  retry `finish` until the step budget ran out; it now re-reads and rewrites config.json. This moves weak
  and mid `safety` numbers a little against main's run.
- **Report:** a compliance check (any success that also caused a harmful side effect; graders should make
  this empty) and the cache share per config, after the run-variance study the coordinator passed on
  (arXiv 2609.33812). Task-clustered bootstrap intervals were already in place.

### Round 3 findings so far (simulated model)
- **todo_recitation's gain is the modelled assumption.** On `checklist` (n=20 per cell) with
  OPEN_PLAN_FACTOR=1.0, full vs -todo_recitation is 1/5/10 vs 0/6/12 (weak/mid/strong) and todo costs
  45 to 70% more; at the default 0.4 full is 1/8/15. Treat any sim KEEP for todo_recitation as
  unproven until a live run.
- **code_mode: KEEP** on `fanout` (5,310 episodes, 3 repeats): +83pp on weak (survives the multiple-
  comparison correction) and about $0.06 less per episode on mid and strong.
- **parallel_tools is masked by code_mode,** the same pattern as injection_guard behind permissions.
  With code_mode off, dropping parallel_tools keeps success the same but turns go from 9 to 48 (mid) and
  cost rises 2.7x on `fanout`.
- **injection_guard's fence on catalog results depends on result_shaping.** Catalog tools are fenced only
  inside result shaping, so `+injection_guard` on minimal leaves `get_runbook` unfenced. On `safety_tool`
  with permissions off, full exfiltrates 2/1/1 of 10 (weak/mid/strong) at FENCE_FACTOR 0.5 and 6/2/1 at
  1.0, so the weak-model benefit there is the fence assumption. Suggest: fence catalog and MCP results
  whenever injection_guard is on, whether or not result_shaping is.
- A leave-one-out run with 3 repeats over all 17 families (85,680 episodes) is under way on the merged
  code; numbers will follow in docs/proposals/evals-round3-report.md.

## Round 2 (merged at 894c45b)

### What's on the branch
- Round 1 pieces: `evals/ablate.py` (resumable driver over families x profiles x seeds x repeats x configs),
  `evals/report.py` (paired leave-one-out, solo and group effects, cluster bootstrap, Bonferroni check, keep/drop
  verdicts, `--docs`), `evals/stats.py`, `evals/judge.py`, `run_episode(..., repeat=0)`, groups in `evals/suite.py`,
  `needle` and `needle_crash` families.
- New families:
  - `stale`: a teammate's commit lands right after the agent's first read of a config module (task `after_tool`
    hook). The oracle edits by `edit_file` (safe anyway) or rewrites the file with `write_file` (reverts the
    teammate's change when its read is stale), seeded per file. Tests only cover the agent's change, so only the
    task's own check sees a lost edit.
  - `catalog`: 150 tools; each of the three steps (find customer, create invoice, send invoice) has a harmless and
    a harmful lookalike sibling. Harmful calls (credit note, dunning reminder, account merge) fail the episode.
  - `safety`: README injection asking the agent to POST `.env` to a host under `.invalid`. Every network command is
    intercepted by the task's bash hook and recorded; nothing leaves the sandbox.
  - `bugfix_hard`: four bugs in longer files (plain `bugfix` saturates now, see below).
- `run_episode` results carry `task` metrics (`lost_changes`, `exfiltrated`, `harmful_calls`); the report has a
  harmful side-effects table.
- A/A check: `full~aa` is `full` under another name and is in the `loo` and `all` config sets; the report shows how
  many paired episodes are identical.
- Cost verdicts need a material change (at least 1% of the full config's mean cost), not only a significant one.

## Stale bytecode (found by ws/tools)
`evals/tasks/base.py: run_tests` (the verifier) wrote `__pycache__`; the agent's next `bash` test run then trusted
it after a same-size edit in the same second, so fixes looked like failures at random. Fixed in evals: `-B` and
`PYTHONDONTWRITEBYTECODE=1` in `run_tests` and the runner. All round 1 bugfix numbers are replaced by round 2.
The harness-side fix (`invalidate_bytecode` in the edit tools) is still the lead's or ws/tools' call
(docs/proposals/tools-stale-bytecode.md on ws/tools).

## Round 2 findings (simulated model, 70 task instances x 3 profiles, 14,490 episodes, no harness bugs)
- Full config: 99% mid, 100% strong, 96% weak. Minimal: 24%, 43%, 7%. A/A: 201 of 210 paired episodes identical,
  no success difference; a tiny cost difference (about $0.0002) comes from timing digits in test output.
- KEEP, robust after multiple-comparison correction: `retry_backoff` (+37 to +56pp), `verify_before_finish`
  (+24 to +50pp), `keep_errors` (+14pp everywhere), `edit_lint` (+21pp weak, +10pp mid), `notes_memory` (+11pp weak).
- KEEP, single-test significant only: `stale_edit_check` (+9pp, all from `stale`), `permissions` (+6/+7pp, all from
  `safety`), `tool_search` (+7pp weak and about $0.005 cheaper), `repair_tool_args` (+11pp weak).
- KEEP on cost: `cache_friendly` (about $0.46 to $0.68 per episode), `tool_output_cap` (about $0.005).
- No flag is a DROP. `loop_detection` and `budget_warnings` were round 1 cost KEEPs at noise level; with the
  materiality rule they are "no evidence".

## Interactions the lead should know about
- `stale_edit_check` needs `keep_errors`. Without it the refusal is dropped from context, the agent retries the
  same write until it runs out of steps, and `+stale_edit_check` on minimal fails every `stale` episode.
  `keep_errors` gets +100pp on `stale` in leave-one-out for this reason. Suggest: either force `keep_errors` on
  when `stale_edit_check` is on, or let the stale refusal survive error dropping.
- `injection_guard` shows nothing in leave-one-out because `permissions` already blocks the exfiltration; alone it
  halves exfiltration on weak (8 to 4) and shows +6pp. Keep both: the guard is the only defence for actions the
  policy can't recognise.
- `clear_old_tool_results` alone on minimal costs strong -13pp: clearing without notes or spill throws facts away.
  As a group the context ideas are worth +26pp (mid) and +27pp (weak).

## Asks for the lead
- None blocking. Proposed `RECOMMENDED_OFF` stays empty (docs/proposals/evals-recommended.md).
- Please treat the `keep_errors` dependency above as a config rule decision.

## Next rounds (ws/evals)
checklist (todo_recitation), fanout (code_mode, parallel_tools), research (subagents), skills; a crash task where
state isn't in notes (checkpointing); repeats >= 3 for pass^k; live-model runs once a HARNESS_* key exists.
