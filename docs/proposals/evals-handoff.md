# ws/evals handoff, round 1 (Dec 17)

Branch `ws/evals`, based on main 2a64847. Only files under `evals/`, `tests/test_evals_*`, `docs/EVAL_REPORT.md`
and `docs/proposals/` changed. Full test suite passes (`python -m unittest discover -s tests -t .`).

## What's on the branch
- `evals/ablate.py`: driver over families x profiles x task seeds x repeats x configs on a process pool.
  Config sets: `loo` (full, minimal, -flag for every `config.all_flags()`), `solo` (+flag), `groups`, `all`,
  or a comma list. Appends to `episodes.jsonl` and skips finished jobs, so long runs resume.
  `python -m evals.ablate --families all --seeds 10 --configs loo --out results/run1 --report`
- `evals/report.py`: leave-one-out effects paired on task instance, 95% cluster bootstrap over instances,
  Bonferroni check across flags x profiles, per-family attribution, solo and group tables, KEEP / MIXED / DROP /
  NO EVIDENCE per the WORKSTREAMS rule ("not exercised" when switching a flag off changed nothing in any
  episode). `--docs` writes `docs/EVAL_REPORT.md` and `docs/proposals/evals-recommended.md`.
- `evals/stats.py` (Wilson, pass@k, pass^k, cluster bootstrap, paired delta), `evals/judge.py` (calibration
  gate for an LLM judge in future live runs: kappa >= 0.7 on >= 10 labelled examples, else no judge).
- `evals/runner.py`: `run_episode(..., repeat=0)`. repeat > 0 reruns the same task instance with fresh model
  noise (pass^k). repeat=0 is byte-for-byte the old behaviour.
- `evals/suite.py`: `config_by_name` also takes several flags and groups: `-@context`, `+@recovery`,
  `-compaction,notes_memory`. `GROUPS` lists overlapping ideas.
- `evals/tasks/needle.py`: `needle` and `needle_crash` families (ten ~14k-token logs, grep-then-read,
  notes, guessing when a fact is lost, crash at step 14).

## Findings (simulated model, 30 task instances x 3 profiles)
- Strong, robust (survive multiple-comparison correction): `verify_before_finish`, `retry_backoff`,
  `notes_memory` (weak profile). `cache_friendly` and `tool_output_cap` cut cost on all profiles.
- Leave-one-out under-credits overlapping ideas. The context group (cap, spill, read window, clearing,
  compaction, notes) is worth +60pp (mid) and +63pp (weak) as a group though no single member is significant
  alone. Suggest the recommended-config rule also accepts a group-level KEEP for overlapping members.
- `clear_old_tool_results` alone (on minimal) costs strong -30pp on needle: clearing without notes or spill
  throws facts away. It should not ship without `notes_memory` or `spill_to_file`.
- `checkpointing` adds ~$0.016/episode with no success gain even on `needle_crash`, because notes on disk
  already let a restarted agent continue. Needs a crash task where state isn't in notes before judging.
- Most flags are "not exercised" yet (safety, tooling, stale edits, skills): their families are next.

## Asks for the lead
- None blocking. No lead-owned file changed.
- Caveat for `recommended.py`: no flag is a DROP yet. Please don't switch off "no evidence" flags
  until their families exist.

## Next rounds (ws/evals)
catalog (tool_search, tool_examples), stale (stale_edit_check), safety (permissions, injection_guard),
checklist (todo_recitation), fanout (code_mode, parallel_tools), research (subagents), skills; then repeats >= 3
for pass^k, a live-model runner hook once a key exists.
