# Evals round 17: exit reason per episode, regrade probe, fixed prefix audit

Branch ws/evals on main 1c59841 (round 17 merged). The three items intake 17 scheduled for ws/evals.

## Exit reason per episode (benchmark trace audit)

Every episode record now has `exit_reason` (done_right, done_wrong, step_cap, context_overflow, model_error,
crashed, grader_error, harness_bug, other_error) and `exit_mismatch` (pass_without_finish, pass_with_error).
`python -m evals.exits episodes.jsonl` prints the endings per config, claimed-done-but-wrong runs by family and
the mismatches. The gate prints both arms' endings under the verdict (report only).

From the round 15 settings-map episodes (18,144):

- recommended: 110 done right, 8 done wrong, 8 out of steps of 126; claimed done but wrong 7% of finished runs,
  mostly tools_long_output (3) and tools_catalog (2).
- minimal (sample of 252 episodes on this main): 102 end in a model error (no retries), 85 done wrong.
- Mismatch worth a decision: bugfix_hard counts 133 passes from runs that never finished, all weak profile:
  the bugs were fixed in the files but the run hit the step cap before claiming done. That is about half of
  weak's bugfix_hard passes across the map. The grader scores files, not the exit (a choice the audit's
  `unfinished` probe already reports). Question for the lead: should a pass need a finish? If yes, weak
  bugfix_hard success roughly halves and step-saving features would show more there.

## regrade audit probe (grader as software under test)

`regrade`, must pass: the gold workspace graded a second time gives the same verdict, and the first grading
changed no file. All 21 families pass on seeds 0 and 1. `--repeats N` still covers repeat grading of every
probe.

## Fixed prefix audit (with the lead)

`python -m evals.prefix` records the first request on a trivial task (empty project, "Say hello, then finish.")
per preset and profile, split into system prompt, tool schemas and first message. The harness loads no
instruction files.

| preset (any profile) | system | tool schemas (count) | first message | total |
|---|---|---|---|---|
| recommended | 381 | 1386 (14) | 20 | 1787 |
| full | 381 | 1386 (14) | 20 | 1787 |
| minimal | 114 | 482 (7) | 6 | 602 |

Tool schemas are 78% of recommended's fixed prefix. Profiles do not change it. The baseline is tracked in
evals/data/prefix_baseline.json; tests/test_evals_prefix.py fails when any part grows more than 10% (and 20
tokens) over it. To accept growth, rerun with `--save` and say why in the commit.
