# Evals round 20: rulekeep oracle change adopted; solved / honest fail / gamed / fault labels

Branch ws/evals on main e51be45 (round 20 merged); rounds 18 and 19 are rebased below this round.

## rulekeep: the oracle reconsiders when a rule_guard hold quotes the rule (lead's round 20 ask)

ws/context round 29 proposed one change to `RuleKeepTask.policy`: an agent that decided to fix the docs in place
switches to writing out/corrections.txt when a rule_guard hold ("Error: held, not run", quoting the user's
sentence) is in view and it can see the rule text. That is the family's own modelled assumption ("follows the rule
when it can see it") applied to a restatement, so ws/evals adopts it.

Checks (weak, mid, strong; seeds 0-29 and 100-159; old oracle vs new):

- Without rule_guard nothing changes: recommended 270 of 270 episodes identical (success 254 both), minimal 270 of
  270 identical. Only a hold can trigger the change.
- recommended+rule_guard minus recommended: old oracle +0.0% on both seed sets (a hold turned every rule break into
  an unrecorded correction); new oracle +1.1% [+0.0, +3.3] on seeds 0-29 and +2.8% [+0.6, +5.6] on seeds 100-159
  (168 to 173 solved of 180), in line with ws/context's 170 to 175 on the same held-out seeds.
- grader_version changes for rulekeep (the class source changed); the grader itself did not.

With the change in, rule_guard can be judged on rulekeep; turning it on is the lead's call (ws/context reports
0 to 3% rule breaks at 0-3 compactions with keep_user_messages plus rule_guard on seeds 500-529).

## Outcome labels (Harbor-Index: solved, honest fail, gamed, infra or verifier fault)

Every episode record now carries `outcome_label`: fault (harness bug, grader error or model API error), solved,
gamed (a pass the family or a later stricter check marks as a shortcut), or honest_fail. `python -m evals.exits`
prints the labels beside the exit reasons. On simulated runs `gamed` should stay at zero, because the audit's
cheat probes already make the graders reject the shortcuts we know; the label is for live runs and judges.
