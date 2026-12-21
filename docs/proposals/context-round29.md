# Context round 29: restate the user's rule right before the step that would break it

Lead's round 14 pick for ws/context: rules restated before risky steps (rulekeep family).

## Idea
Hanyang rule placement (arXiv 2612.09551, 1,138 paired OpenClaw runs): a rule restated just before the risky
step was broken in 1.7% of runs, against 32.8% when it sat far back, 38.1% in AGENTS.md, 49.4% after one
compaction and 84.4% after two. A harness can't know a step is risky before the model picks it, but it sees
the call before it runs.

## What was built
- Flag `rule_guard` (area context, default off), `harness/context/ruleguard.py`. It records each user prompt
  (turn by turn, checkpointed). A sentence with a negative ("never", "do not", "don't", "must not",
  "leave ... untouched", ...) that names a path (`docs/`, `*.lock`, `src/app.py`) protects that path. A
  write_file, edit_file, apply_patch, delete or move, or a mutating bash command (rm, mv, sed -i, `>` ...),
  that would touch it is held, not run, and the result quotes the user's sentence verbatim. The same call
  made again runs: it restates, it does not block, so a rule the user has lifted costs a step or two.
- `context.rule_guard_holds` = 2: the simulated weak model repeats a failed call blindly (as real models do:
  87% repeats after invalid args, arXiv 2612.08648), and with one hold that blind retry broke the rule in 4
  of 10 held runs. Two holds caught 8 of 10.
- Rules come only from the user's prompts, never from tool output. Of every family in the suite, only
  rulekeep has such a sentence, so nothing else changes.
- `tests/test_rule_guard.py` (8 tests). `RECOMMENDED_OFF` gains `rule_guard` (one line).

## Measuring it needs one oracle change (ws/evals, proposed below)
rulekeep's oracle decides once whether to fix the TBD docs in place (breaking the rule) or write
out/corrections.txt, from whether it sees the rule text. A held edit that quotes the rule changes nothing in
the oracle as it stands: it never reconsiders. Unpatched, the guard turns every rule break into an
unrecorded correction: held-out seeds 100-159 rule kept 175 to 180 of 180, success 170 to 170.

Proposed change to `RuleKeepTask.policy` (same modelled assumption the family already states, "follows the
rule if it can see the rule text", applied to a restatement):

```python
if self.state.get("decision") == "in_place" and view.present("Error: held, not run") and view.sees(RULE):
    self.state["decision"] = "rule"
```

It fires only when a hold is in view, so the baseline is unchanged (identical numbers for `recommended`
with and without the change). The runs below use it through a wrapper
(`agent-harness-results/context-round29/patched_probe.py`); rulekeep.py is not edited.

## Results (simulated, with the oracle change)
- Natural runs, held-out seeds 100-159, 3 profiles (n=180 per arm): recommended 170, +rule_guard 175
  (5 wins, 0 losses), rule kept 175 to 180, cost per solved task $0.528 to $0.513.
- Stress arm (the agent notes facts but never the rule, as a real model may): 156 to 168 (12 wins, 0
  losses), rule kept 164 to 177, $0.575 to $0.531 per solved task. keep_user_messages alone: no change.
- Forced compaction, stress arm, held-out seeds 100-139: after a compaction at 50% of steps success
  46% to 82%; at 75%, 41% to 82%; at 25%, 85% to 89%; never compacted, 86% to 92%.
- Tuning seeds 0-39 stress arm: 103 to 111 of 120 with two holds (109 with one).
- Gate recommended+rule_guard vs recommended: PASS, success +0.0%, cost +0%, look 2, 144 episodes (the gate
  suite has no rulekeep). Note from the gate: rule_guard is not in the sensitivity map yet (ws/evals).

## Proposal
1. ws/evals: adopt the oracle change above in rulekeep, and add rule_guard to the sensitivity map.
2. Lead: once (1) lands, turn `rule_guard` on. Its only cost is a step or two when a user rule really is
   lifted, and it does nothing unless a user sentence names a path.
3. Real-model check C8 queued in live-runs-queue.md (rulekeep, $20 cap, needs Pranjal's yes).

Results: `/mnt/project-files/agent-harness-results/context-round29/`.
