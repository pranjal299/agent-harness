# Context round 27: why rule compaction lost on long reads, and the fix

Lead's round 11 pick: find why `rule_compaction` loses on longread and on late compactions, then rerun on held-out seeds.

## Cause

Traced longread seed 115 (strong profile, forced compaction at 50%). The agent read `doc_07.md`, but its `note` call that
turn failed (invalid arguments), so OWNER-7 was never written down. At compaction, rule compaction cut that read's output to
its first 400 characters. The fact sat further down, so it was gone, while the `read_file` call itself stayed visible and
`doc_07.md` was listed under "Files already read". The agent therefore treated the doc as done, and at the end it guessed
OWNER-7 instead of re-reading. A summary compaction does not lose it, because the summarizer reads the full output.

It is not the read position (the lead's guess): the calls and the ledger were intact. It is an output whose content was
never acted on, cut while still looking consumed.

## Fix

New parameter `context.rule_keep_unused_chars` (default 8,000; only read when `rule_compaction` is on). Before cutting,
rule compaction keeps whole the newest exploration outputs that no later successful action drew on, judged by the same
`_used_later` test that episode eviction already uses (path or a distinctive identifier in a later non-exploration call),
up to that many characters. Everything else is cut as before. No task knowledge, no model call.

Tests: `tests/test_rule_compaction.py` (+2): an output whose note failed is kept whole, a noted one is still cut;
budget 0 or a budget smaller than the output keeps nothing.

## Results (simulated model)

Forced-compaction probe (`evals/compaction_probe.py`, longread + needle + rulekeep, 3 profiles, compaction at 25/50/75%).
Paired bootstrap over all episodes, fixed rule compaction vs the preset:

| seeds | vs `recommended` | vs old rule compaction | cost vs `recommended` |
|---|---|---|---|
| tuning 0-19 (n=540) | +5.0 [+2.6, +7.6] | +2.6 [+0.9, +4.8] | -4% |
| held-out 200-239, untouched (n=1080) | +4.4 [+2.1, +6.7] | +3.9 [+2.4, +5.6] | -2% |

Loss from one forced compaction at 25/50/75%, held-out 200-239: preset -5/-7/-6%, old rule -3/-6/-7%, fixed rule +1/-2/-3%.
Longread at 50%: old rule -13%, fixed -4% (same as the preset). Facts kept 98-99%. The held-out 100-119 set that the lead
used went from -7/-13/-20% to 0/0/0% on longread, but I traced on it, so it is not counted as held-out here.

Natural compaction (`evals/context_ablation.py`, trigger 0.15, 60 seeds, only the weak profile compacts):

| seeds | preset | fixed rule | $/solved |
|---|---|---|---|
| 0-59 | 66.7% | 65.0% (-1 of 60) | 0.645 to 0.633 |
| 100-159 | 63.3% | 63.3% (0 of 60) | 0.696 to 0.665 |

Natural compaction is a tie in success at about 4% lower cost per solved task.

Gate (`python -m evals.gate --baseline recommended --candidate recommended+rule_compaction`): see the bottom of this file.

## Proposal

Lead: consider turning `rule_compaction` on in the preset (move it from RECOMMENDED_OFF to RECOMMENDED_ON). Forced
compaction now beats the summary preset on fresh held-out seeds, natural compaction ties at lower cost, and it needs no
model call. Before shipping it, real-model check C6 in `live-runs-queue.md` still applies, since the simulated
summarizer and the simulated reader are stand-ins for a real model.

Results: `agent-harness-results/context-round27/`.

## Gate

`PASS: recommended+rule_compaction vs recommended after 144 of 360 episodes (look 2). success +0.0% [+0.0%, +0.0%];
cost +0% [+0%, +0%]`. The gate suite rarely reaches the compaction trigger, so it shows no regression elsewhere but
says nothing for or against the gain above, which comes from the probe and the natural-compaction runs.

## Note for the lead: full suite

`python -m unittest discover -s tests -t .` fails 42 + 100 tests (MCP fake servers closing on initialize, KeyErrors on
server names) both on this branch and on main at 1d72625. The same files pass when run alone, so it looks like
interference between tests in a full run, not this change.
