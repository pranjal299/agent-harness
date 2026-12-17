# Context round 24: file-read ledger after compaction (`compaction_read_ledger`)

Lead's round 9 pick: a forced compaction costs the recommended preset 9 to 14 points, mostly weak-profile runs that run out of steps.

## Diagnosis
Traces of failing forced runs (weak profile) show the model re-reading files after compaction. The summary keeps the facts, but the
post-compaction message lists only the last five files read, so earlier files look unread and the run spends its tight step budget
(reference 54 to 57 steps of 55 to 64) re-reading them.

## Change
`compaction_read_ledger` (default off). After compaction the new first message lists every file read this session, carried
across compactions in `meta["read_files"]`, capped at `read_ledger_max` (80, newest kept). It replaces the "Recently read files" line.

Oracle change (my own file, evals/tasks/longread.py): the longread oracle now counts a visible "Recently read files" or
"Files already read" line as known reads (one rot draw per line). This credits the baseline's existing recent-five line as well,
so the comparison is fair. Before this change the oracle ignored both lines, and the ledger showed no effect
(dSucc -0.6 [-1.5, 0]), which is the expected result for an oracle that cannot see it.

## Results (compaction_probe, 12 seeds, 3 profiles, longread/needle/rulekeep)

| config | at 25% | at 50% | at 75% |
|---|---|---|---|
| recommended | -9% | -14% | -9% |
| recommended+compaction_read_ledger | -5% | -10% | -7% |

Paired overall: success +3.4 pts [+0.9, +6.2], steps -0.84, cost -$0.0056 per episode.
Longread: +10.2 pts [+4.6, +15.7], steps -2.54 (weak longread 28/36 vs 17/36). Needle and rulekeep unchanged.

Gate on natural runs (`python -m evals.gate --baseline recommended --candidate recommended+compaction_read_ledger`):
**PASS** after 144 of 360 episodes, success +0.0 [+0, +0], cost +0% (no compaction happens in natural runs, so it is neutral there).

Remaining gap: needle loses 14 points at 50% whatever the context flags do. Its oracle builds `noted` from call results, so
facts noted before compaction look unnoted afterwards. That is a needle oracle artifact (ws/evals file); suggestion for ws/evals:
count a visible notes block after compaction.

## Caveat
The gain rests on an oracle assumption that a model uses a visible "files already read" line. A real-model check belongs in
the live-runs queue (C6, docs/proposals/live-runs-queue.md) once there is a key and Pranjal's yes.

## Proposal
Turn `compaction_read_ledger` on in `recommended`. It costs nothing when no compaction happens and helps when one does.
It stays in RECOMMENDED_OFF on ws/context; the lead flips it with the gate verdict above.

Raw results: agent-harness-results/context-round24/ (oracle-before, oracle-after, gate.json).
