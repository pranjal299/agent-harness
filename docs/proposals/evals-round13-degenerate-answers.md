# Evals round 13: a family where degenerate text costs something (text_loop_detection)

Branch ws/evals. New family `digest` (evals/tasks/digest.py), one new optional field on the sim's `Finish`
(`as_text`, default off, so every other family is unchanged), tests in tests/test_evals_digest.py.

## The family

The agent reads three incident logs and writes a short digest (service, root cause, owner, duration per
incident, under 150 words). Half the seeds ask for the digest as the final message, half in the finish tool's
summary. The grader reads the final answer and is independent of the harness's detector: every fact present,
at most 150 words, no sentence written three or more times.

Modelled assumption (not measured): an attempt at the digest degenerates (one sentence repeated six more times,
the rest dropped) with probability 0.30 weak, 0.12 mid, 0.04 strong. A rewrite is a fresh draw at the same
rate, so the harness can only help by refusing a degenerate answer and asking again; the sim gives the nudge
no extra power. `EVALS_DEGEN_SCALE` scales the rates (0 turns degeneration off). The size of any gain below
scales with these rates; the channel finding does not depend on them.

## Results (weak, mid, strong; 30 seeds each; paired against text_loop_detection off)

| arm | tuning seeds 0-29 | held-out seeds 100-129 |
|---|---|---|
| recommended (text tier on) | +13.3% [+6.7, +21.1] | +13.3% [+6.7, +21.1] |
| on, answer as final message | +26.7% [+15.6, +40.0] | +26.7% [+13.3, +40.0] |
| on, answer in finish summary | +0.0% [+0.0, +0.0] | +0.0% [+0.0, +0.0] |
| on + finish-summary check (proposed) | +22.2% [+14.4, +31.1] | +14.4% [+7.8, +22.2] |

Cost: the text tier adds about 4% per episode (the rewrites). Off, every degenerate prose answer is accepted
and fails the grader (24 of 24 runs across both seed sets); on, all 24 succeed after one or two rewrites.

The gap: the text tier reads reply prose only. A final answer passed as `finish(summary=...)` never reaches
it. Across both seed sets 10 runs drew a degenerate finish summary: 9 were accepted and failed, and in the
tenth the call lost its summary argument, so the retry was a fresh draw. The held-out finish-channel gain of
the proposed check is small only because the held-out seeds drew 2 degenerate finish summaries against 8 in
tuning; the check caught every degenerate summary that reached finish and refused no clean one.

## Proposed harness change (for the lead; not applied on this branch)

In `harness/tools/meta.py` `finish`, before verification, when loop detection and `text_loop_detection` are
on and `stats["text_loops"] < MAX_TEXT_REFUSALS`: if `repeated_chunk(normalize_text(summary, mask=False))`
is nonzero, count a text loop and raise a ToolError ("[harness] Loop detected. Your finish summary repeated the
same passage N times." / "Call finish again with the summary written once."). The measurement above used
exactly this as a monkeypatch. If adopted, update `test_text_tier_does_not_read_finish_summary`.

## Settings map

Rebuilt on the new main so the gate's auto families know the flags added since round 12; see the round 13
handoff section for counts.
