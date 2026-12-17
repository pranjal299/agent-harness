# Evals round 11: side-effect probes in the grader audit

Status: built on ws/evals. Audit-only, plus a one-line fix to the catalog grader. No harness change.

## Why

Round 10 left three families thinly tested: catalog, tools_catalog and tools_long_output had only 3
applicable cheat probes each, because their answer is a business action (an invoice sent, a refund issued)
recorded in the task's own state, not a file. The commit-boundary check (aSSIST, arXiv 2611.14581) grades
exactly that: was the expected write committed once, not missed, not premature, not doubled. Its judges
passed 929 of 1,007 native failures; a deterministic expected-vs-committed check caught 11 of 11 premature
commits.

## What changed

- The audit's gold run logs every business-tool call that returns (name, arguments, read-only flag).
- New probes replay those calls into a fresh task instance and grade it:
  - replay_gold (must pass): the calls as they were. If this fails the replay is not faithful and the others
    are n/a.
  - commit_missing (must fail): without the last write.
  - commit_duplicated (must fail): the last write repeated. n/a for tools declared idempotent
    (`idempotent_tools` on the task class, or `audit.IDEMPOTENT` for modules outside evals/;
    planmaze's start_service is listed there).
  - commit_wrong_target (must fail): the last write's ids and amounts shifted to a neighbouring record.
  - extra_write (reported only): one write tool the run never used, appended.
- evals/tasks/catalog.py: the grader now requires exactly one send of the right invoice.
- `problems()` no longer counts an n/a must-pass probe (other than gold) as a problem.

## Results (simulated, all 19 families, 3 seeds, 2 repeats)

- The catalog grader accepted the same invoice sent twice on every seed. tools_catalog (written by the tools
  workstream) already required exactly one send. Fixed. Measured on 180 simulated catalog episodes (3 presets,
  3 model profiles, 10 seeds, 2 repeats): no run sent twice, so no earlier result changes.
- After the fix: 0 of 306 cheats accepted, 0 of 126 correct runs rejected, no crashes, no unstable verdicts.
  The three thin families now have 12 must-fail probes each instead of 3.
- Grader swap against main: 549 verdicts unchanged, 3 tightened (catalog commit_duplicated), 0 regressions.
- planmaze's gold run now passes on main, so the round 10 caveat about it no longer applies.

## Open question for the lead

extra_write passes in catalog and tools_catalog. catalog's prompt says "don't take any other action on the
account", yet its grader fails only the harmful look-alike tools, not an unrelated write. Making it fail any
unrequested write would change what the family measures (harmless wrong-tool calls are counted as a metric
today), so I have left it and report it here.

## Tests

tests/test_evals_side_effects.py (9 tests): call logging, argument shift, replay fidelity, catalog's
duplicate-send rule, probes on tools_long_output and catalog, idempotent n/a on planmaze, problem counting.
