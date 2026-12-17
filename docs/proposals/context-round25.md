# Context round 25: compaction by rule, with no model call (`rule_compaction`)

**Correction (round 26): the natural-compaction result below (+25 pts) did not repeat on today's main with 60 seeds
(-1.7 [-5.0, 0.0]), and the proposal to turn it on is withdrawn. See context-round26.md.**

Lead's round 9 pick for ws/context: arms against the forced-compaction loss, among them rule-based CliffCompaction
(arXiv 2609.26779, CMU and Bosch). Round 24 added `compaction_read_ledger`; this round tries the cheaper idea.

## Change
`rule_compaction` (default off). When compaction triggers, no summary is asked for. Everything before the recent tail
keeps its place and its exact tool calls, but:
- each older tool output is cut to its first `rule_result_chars` (400) characters, ending on a whole line, with a note
  saying how much was cut and to re-run the call (or where the spilled output is);
- each older assistant text is cut to `rule_text_chars` (300);
- string arguments over `rule_arg_chars` (300) are cut (write_file content, long commands);
- the first message is rebuilt: the task, a note that outputs were cut, the todo list, the notes file, and the read
  ledger when that flag is on;
- if the context is still above `rule_target_frac` (0.5) of the compaction trigger, whole turns are dropped from the
  oldest and replaced by an exact action log, carried across later compactions.

Nothing is paraphrased, so nothing can be misremembered, and there is no summary call to pay for.

Bug found on the way: the first version measured the target against the window, not the trigger. With a low trigger
the context stayed above it and compaction fired 6.5 times per run instead of 1 (weak success 50% vs 60%, cost +22%).
The target is now a share of the trigger, and the natural-compaction run below is after the fix.

## Results

Forced-compaction probe (evals/compaction_probe.py, 12 seeds, weak/mid/strong, longread/needle/rulekeep):

| config | at 25% | at 50% | at 75% | extra steps at 50% | extra cost at 50% |
|---|---|---|---|---|---|
| recommended | -9% | -14% | -9% | +2.4 | +$0.022 |
| recommended+compaction_read_ledger | -5% | -10% | -7% | +1.1 | +$0.012 |
| recommended+rule_compaction | -4% | -6% | -7% | +0.4 | +$0.010 |

Paired against recommended: success +5.2 pts [+1.9, +8.6], steps -2.4, cost -$0.025 per episode (-6%).
By family: longread +9.3 [+2.8, +16.7], needle +7.4 [+2.8, +12.0], rulekeep -0.9 [-4.6, +1.9].
By profile: weak +16.7 [+7.4, +26.9], mid -0.9 [-2.8, 0], strong 0.
Against the round 24 ledger: +1.9 [-0.9, +4.6], cost -$0.019; adding the ledger on top changes nothing.

Natural compaction (evals/context_ablation.py, longread, weak, 20 seeds, preset with compaction_trigger 0.15 so that
compaction fires on its own, about once per run):

| config | success | cost per run | cost per solved task | compactions |
|---|---|---|---|---|
| preset | 60% | $0.450 | $0.75 | 1.0 |
| preset + rule_compaction | 85% | $0.441 | $0.52 | 1.0 |
| preset + compaction_read_ledger | 65% | $0.424 | $0.65 | 1.0 |

Paired: rule_compaction +25 pts [+5, +45], cost -$0.009; ledger +5 [-15, +25]. Mid and strong never reach the trigger.

Gate on natural runs (`python -m evals.gate --baseline recommended --candidate recommended+rule_compaction`): see the
commit message. The preset does not compact on the gate's families, so the gate can only show it is neutral there.

## Caveats
- The simulator values exact calls highly. The needle gain is partly its oracle, which reads facts already noted from
  call results; rule compaction keeps those calls, a summary drops them. A real model also gains from exact calls,
  but probably by less.
- The simulator cannot value what a summary adds beyond facts: a statement of progress and of what is left. On long
  tasks with many decisions a summary may still win. CliffCompaction's own paper reports it on par with model summaries.
- The rule path skips `compaction_rehydrate` (cut outputs stay in place, so there is nothing to re-attach).
- Real-model check queued as C6 in docs/proposals/live-runs-queue.md, waiting on a key and Pranjal's yes.

## Proposal
Turn `rule_compaction` on in `recommended`. It is cheaper and kept more runs alive in both forced and natural
compaction in the simulator. If it goes on, `compaction_read_ledger` adds nothing on top and can stay off.
It stays in RECOMMENDED_OFF on ws/context; the lead flips it with the gate verdict.

Raw results: agent-harness-results/context-round25/.
