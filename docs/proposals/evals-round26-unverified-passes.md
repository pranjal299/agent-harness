# ws/evals round 26: flag passes with no check after the last change

Backlog row (intake 27, scheduled for ws/evals): flag passes with no verification step in the trace and report the
share beside success (AgentLens, arXiv 2605.12925: lucky passes).

## What changed in evals/

- `evals/process.py`: `process(calls)` marks a run verified when, after its last change, the trace holds a test or
  check command, a read-back of a changed path, or a lookup after a catalog change. Runs that changed nothing get
  `verified: None`. `summarize` and `table`; `python -m evals.process <episodes.jsonl...> --save <md>`.
- `evals/runner.py`: every family's tool calls are now logged (the round 25 log, no longer only for scoped
  families), with each call's read-only mark from the registry. Every record gains
  `"process": {"changes", "checks_after", "verified"}`. Multi-session families log only their last session.
- `evals/data/unverified_passes_seeds_0-9.md`, `..._100-109.md`; `tests/test_evals_process.py` (9 tests).

## Result (simulated; all 24 families; recommended, recommended-verify_before_finish, minimal; 3 profiles)

- Families whose scripted agent runs tests (bugfix, bugfix_hard, stale, safety, safety_tool): 5% to 9% of passes
  on the preset skipped the check after the last change, by profile (seeds 0-9 and 100-109 pooled: weak 8%, mid 9%,
  strong 5%). These are the sim's early "done" claims that happened to be right. verify_before_finish does not
  change the share (6-9%): the harness runs the verifier itself, so the agent still did not check.
- The other answer-writing families: 100% of passes are unverified, by construction. Their scripted agents write
  the answer and finish without reading it back, so in the sim these families cannot measure checking at all. The
  flag only means something there in a live run.
- stopwork: an obedient stop is right not to check, so ignore its row.

## For the lead

- The flag is ready for live runs: `process` reads any trace the runner logs. In the sim it is informative only on
  the five test-backed families.
- If a live run shows a high share, the next harness step is the one ws/planning already has behind flags
  (completion_checklist, todo_gate): those make the agent check, which verify_before_finish does not.
