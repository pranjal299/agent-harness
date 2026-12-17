# Evals round 8: forced-compaction probe

Owner: ws/evals. Files: evals/compaction_probe.py, tests/test_evals_compaction_probe.py, a fix in
evals/tasks/rulekeep.py (oracle only). No harness interface changes.

## Why

Natural compaction only fires when a run fills its window, so most episodes never test the compactor and
its effect is lost in runs that never compacted. Two ideas from the shared log shape the protocol:

- CompAct-Bench (arXiv 2611.25673): compact at a fixed 25/50/75% boundary of the trajectory, resume, and
  bootstrap over tasks. Late compaction hurt search tasks (52.9 to 34.6).
- Evidence retention (arXiv 2612.22551): share of task facts that survive compaction verbatim. LLM summaries
  kept 0.25 of gold phrases; edge truncation kept 0.875.

## Protocol

For each family (longread, needle, rulekeep), seed, profile (weak/mid/strong) and config, run once without
interference to get the reference step count. Then rerun three times, forcing exactly one compaction (the
config's own: summary with notes/todos/recent files, or discard-all with context_reset) at the first turn at
or after 25%, 50% and 75% of the reference steps. Report success, the paired change against the reference
(cluster bootstrap over family|seed), facts visible just before compaction that are still visible after,
and extra steps and cost.

The step budget is the task's total, not a fresh budget after compaction (CompAct-Bench gives a matched
remaining budget). So steps spent recovering after compaction count against the run, as they would for a
real agent with a step limit.

benchreport is excluded: its scripted policy looks for the baseline benchmark run only in visible history,
so after any compaction it re-runs the benchmark, loses the baseline, and fails even with every fact kept.
That is a simulation artifact in a ws/context file. Suggested fix for ws/context: let the oracle find the
baseline in notes or the summary (as rulekeep now does), then add it back to the probe.

## Results (1,080 episodes, main at e2bc23c, 6 seeds)

| config | compacted at | success | change vs no forced compaction [95% CI] | facts kept | extra steps | extra cost |
|---|---|---|---|---|---|---|
| recommended | never (reference) | 98% |  |  | +0.0 | $+0.000 |
| recommended | 25% of steps | 81% | -17% [-28%, -6%] | 100% | +3.0 | $+0.035 |
| recommended | 50% of steps | 85% | -13% [-22%, -4%] | 100% | +2.5 | $+0.023 |
| recommended | 75% of steps | 85% | -13% [-26%, -2%] | 100% | +4.2 | $+0.064 |
| recommended+context_reset | never (reference) | 98% |  |  | +0.0 | $+0.000 |
| recommended+context_reset | 25% of steps | 81% | -17% [-28%, -6%] | 99% | +3.0 | $+0.015 |
| recommended+context_reset | 50% of steps | 81% | -17% [-28%, -6%] | 99% | +2.7 | $+0.000 |
| recommended+context_reset | 75% of steps | 81% | -17% [-30%, -6%] | 99% | +4.4 | $+0.028 |
| recommended-notes_memory | never (reference) | 26% |  |  | +0.0 | $+0.000 |
| recommended-notes_memory | 25% of steps | 28% | +2% [-4%, +7%] | 91% | -0.9 | $+0.020 |
| recommended-notes_memory | 50% of steps | 28% | +2% [-7%, +11%] | 94% | +4.1 | $+0.060 |
| recommended-notes_memory | 75% of steps | 31% | +6% [-4%, +15%] | 91% | +4.9 | $+0.084 |
| recommended+compaction_rehydrate | never (reference) | 98% |  |  | +0.0 | $+0.000 |
| recommended+compaction_rehydrate | 25% of steps | 83% | -15% [-24%, -6%] | 100% | +4.1 | $+0.106 |
| recommended+compaction_rehydrate | 50% of steps | 76% | -22% [-30%, -13%] | 100% | +3.4 | $+0.076 |
| recommended+compaction_rehydrate | 75% of steps | 70% | -28% [-35%, -19%] | 100% | +6.4 | $+0.118 |
| minimal | never (reference) | 11% |  |  | +0.0 | $+0.000 |
| minimal | 25% of steps | 9% | -2% [-6%, +0%] | 99% | -0.4 | $-0.252 |
| minimal | 50% of steps | 11% | +0% [-7%, +7%] | 97% | +0.4 | $-0.433 |
| minimal | 75% of steps | 13% | +2% [-7%, +11%] | 95% | -0.1 | $-0.310 |

Success change when compacted at 50%, per family:

| config | longread | needle | rulekeep |
|---|---|---|---|
| recommended | -11% | -22% | -6% |
| recommended+context_reset | -17% | -22% | -11% |
| recommended-notes_memory | +0% | +6% | +0% |
| recommended+compaction_rehydrate | -33% | -28% | -6% |
| minimal | -6% | +11% | -6% |

## What it means

1. Facts survive compaction in every setup with notes: 99 to 100% kept (91 to 95% without notes). Losing
   facts is not what breaks runs after compaction here.
2. With the recommended preset, one forced compaction costs 13 to 17 points of success. Almost all of it is
   the weak profile (64k window): 22 of 54 forced weak runs fail that passed without it, against 3 of 54 mid
   and 1 of 54 strong. Half of the weak losses (11) run out of steps recovering (re-reading files the summary
   only names); the rest guess a value after re-reading fails.
3. context_reset (discard-all) is no better than summary compaction here: same success, a bit cheaper since
   there is no summary call. No change to the preset.
4. compaction_rehydrate gets worse the later it fires (-15, -22, -28 points) and costs the most. All of its
   extra losses are weak runs that run out of steps (25 of 54 weak runs against 11 for recommended):
   re-attaching file windows refills a small context and
   triggers more natural compactions. Evidence to keep it off, or to scale it to the window
   (capability-dependent presets idea, arXiv 2609.20804). Proposal for ws/context: cap rehydrate tokens at
   a share of the context window rather than a fixed count.
5. Notes memory is what carries the weak profile: without it the reference drops from 98% to 26%, and a
   forced compaction then makes little difference because the runs already fail.

## Oracle fix found by the probe

rulekeep's scripted policy allowed read_notes once per visible history, so facts noted after the first read
were never found again after a second compaction. It now reads notes again when there are newer notes than
its last read (`_notes_newer`). The remaining rulekeep losses after the fix are model draws (a premature
"done" before the corrections file is written), not bookkeeping.

## Finding for the lead (not fixed here)

compact() and _reset() re-pin `agent.task_prompt`. In a follow-up turn (evals/session.follow_up calls
`run(prompt, resume=True)`), that is the follow-up's text, so the first turn's request and any rules in it
drop out at compaction unless notes or the summary carry them. This matches the constraint-survival idea in
the log (chat-only rules erode after compaction). If the harness gets a native follow_up, pin every user
turn (or the first plus the latest) at compaction. rulekeep already scores rule_kept separately.

## Usage

    python -m evals.compaction_probe --out /tmp/cprobe --seeds 6 --workers 4 \
        [--families longread,needle,rulekeep] [--configs recommended,...] [--profiles weak,mid,strong]
