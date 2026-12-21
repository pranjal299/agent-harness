# Context round 38: a noted value whose source has changed

Lead's round 23 pick: check a value the agent holds against its source when it uses it (arXiv 2612.11030: stale
held state caused about half of the failures it studied).

## What was built
- `held_value_check` (context flag, off), `harness/context/heldvalues.py`. When the agent writes a note, the
  harness links it to the file its values came from (a path the note names, else the newest read whose output holds
  one of the note's values) and keeps a digest of the file. If the file then changes and the agent has not read,
  written or edited it since, one line is appended at the end of the context ("[harness] state/release.json has
  changed since you noted "...". Read it again before you use that value."), once per change; and the note line is
  marked wherever notes are shown again (read_notes, and the first message after a summary, rule or observational
  compaction or a reset). Reading the file clears it. Append-only: the cache prefix is untouched.
- Task `heldvalue` (class `HeldValueTask` in evals/tasks/longread.py, a file ws/context owns): read
  state/release.json, note the build, read 24 docs; a release job bumps the build part way through; answer.txt
  must end with the build as it is in the file. Oracle: re-reads the file when the build is not in view, when it
  sees a harness line saying the file changed, and otherwise with probability 0.25 before writing the answer.
  Not registered in the suite (evals/suite.py is ws/evals'); proposed below.
- Tests: tests/test_held_value_check.py (6): told once and marked; reading again clears it; the agent's own write
  is not a change; off; off by default.

## Results (simulated)
- heldvalue, held-out seeds 100-139, 3 profiles (n=120 per arm): recommended 34 solved, +held_value_check 104
  (70 wins, 0 losses); build right 34 to 106; cost per solved task $0.885 to $0.300. Tuning seeds 0-19 (n=60):
  25 to 57, $0.60 to $0.27. An oracle bug found on the way (the re-read step skipped noting the doc just read)
  was fixed before these numbers; it had cost 7 runs.
- Other families, seeds 300-309 (stale, bugfix, bugfix_hard, checklist, plangoal, rulekeep; 360 runs a side): no
  change in success or cost.
- Gate recommended+held_value_check vs recommended: PASS, look 2, 144 episodes; cost per solved task $0.1847 both.

## Proposal
1. ws/evals: register `heldvalue` in the suite (and the sensitivity map). Its baseline is low by design: the preset
   has nothing that notices a held value going stale.
2. Lead: turn held_value_check on. It costs nothing where no noted file changes, and the one line it adds is the
   cue the paper's agents lacked. The 0.25 re-check rate is a modelled assumption; a live run on this task can
   measure the real rate.

Results: `/mnt/project-files/agent-harness-results/context-round38/`.
