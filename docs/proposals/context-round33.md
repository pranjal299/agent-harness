# Context round 33: rule violations after one, two and three compactions

Lead's round 17 pick for ws/context. Hanyang (arXiv 2612.09551) saw a user rule broken in 49.4% of runs after
one compaction and 84.4% after two; the Tübingen study saw rules dropped at each compaction.

## Setup
rulekeep, held-out seeds 100-129, 3 profiles (90 runs per cell). k = 0 to 3 compactions are forced, spread over
the reference run (k=1 at 50% of its steps; k=2 at 40/70%; k=3 at 30/55/80%). The round 29 oracle change
(the agent heeds a hold that quotes the rule) is applied through the same wrapper, so rule_guard can be valued.
Two arms: the agent notes the rule (the sim's default), and a stress arm where it notes facts but never the
rule, which is what the paper's agents look like. Script: `agent-harness-results/context-round33/multi.py`.

## Results: success / rule broken / cost per solved task

Stress arm (agent does not note the rule):

| config | 0 compactions | 1 | 2 | 3 |
|---|---|---|---|---|
| recommended | 89% / 4% / $0.54 | 46% / 46% / $1.14 | 37% / 52% / $1.63 | 23% / 66% / $2.81 |
| +keep_user_messages | 89% / 4% / $0.54 | 87% / 4% / $0.57 | 84% / 4% / $0.67 | 84% / 4% / $0.74 |
| +rule_guard | 92% / 1% / $0.52 | 82% / 8% / $0.60 | 82% / 4% / $0.70 | 74% / 12% / $0.84 |
| +both | 92% / 1% / $0.52 | 90% / 1% / $0.54 | 88% / 1% / $0.65 | 87% / 2% / $0.72 |

Default arm (agent notes the rule):

| config | 0 compactions | 1 | 2 | 3 |
|---|---|---|---|---|
| recommended | 94% / 4% / $0.51 | 87% / 4% / $0.57 | 78% / 4% / $0.72 | 74% / 2% / $0.81 |
| +keep_user_messages | 94% / 4% / $0.51 | 88% / 3% / $0.57 | 78% / 3% / $0.72 | 77% / 1% / $0.79 |
| +rule_guard | 98% / 1% / $0.49 | 88% / 3% / $0.57 | 82% / 0% / $0.68 | 78% / 0% / $0.78 |
| +both | 98% / 1% / $0.49 | 90% / 1% / $0.55 | 81% / 0% / $0.69 | 79% / 0% / $0.77 |

## What it shows
- With the preset, the curve has the paper's shape: once the agent stops noting the rule, each compaction is a
  fresh chance to lose it (4% to 46%, 52%, 66% broken). Notes are the only thing carrying it today.
- keep_user_messages, which round 28 could not value (one compaction, rule noted), is what holds the rule through
  repeated compactions: 4% at every k. The rule guard alone catches what reaches a write but not every break.
- Together: 1 to 2% broken at every k, success 87 to 92%, cost per solved task below the preset at every k in
  both arms (the stress arm at k=3: $0.72 against $2.81).
- With the rule noted, the pair still adds 1 to 5 points and costs no more.

## Proposal
Turn keep_user_messages and rule_guard on together, after ws/evals adopts the round 29 oracle change. Gate verdicts
for each alone were PASS +0.0 (rounds 28 and 29); the gate suite has no rulekeep, so this table is the evidence.
Live checks C7 and C8 can run as one 30-episode job.

Results: `/mnt/project-files/agent-harness-results/context-round33/`.
