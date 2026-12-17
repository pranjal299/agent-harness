# Context round 19: batched clearing costs a little and keeps the model's recent reasoning

## Why
The round 4 rerun (docs/EVAL_REPORT.md on main ded9133) lists `batched_clearing` as NO EVIDENCE: about $0.003 more
per episode and no success gain. That is what the simulator can see. What it cannot see is reasoning: on current
Claude models each clearing edit throws away the thinking of every later turn (round 14). Batching exists to make
fewer, larger edits.

## Sweep
`context.clear_at_least` (tokens a clearing or eviction must free before it runs; 4000 is the default, off = clear
as soon as the trigger is passed). All suite families x 20 seeds per profile (agent-harness-results/context-round19/).
"Last 3 kept" is the share of turns whose three most recent turns keep their reasoning.

| profile | config | successes | $/solved | reasoning lost | last 3 kept | edits |
|---|---|---|---|---|---|---|
| weak | no batching | 305 | $0.181 | 58.3% | 69.4% | 1732 |
| weak | 1000 | 305 | $0.182 | 60.7% | 74.1% | 1446 |
| weak | 2000 | 306 | $0.183 | 58.7% | 78.8% | 888 |
| weak | **4000 (default)** | 305 | $0.186 | 49.8% | 86.1% | 541 |
| weak | 8000 | 299 | $0.194 | 36.7% | 93.2% | 264 |
| mid | no batching | 343 | $0.141 | 58.4% | 66.0% | 1628 |
| mid | 1000 | 343 | $0.142 | 60.9% | 70.5% | 1384 |
| mid | 2000 | 344 | $0.142 | 59.5% | 75.0% | 879 |
| mid | **4000 (default)** | 343 | $0.144 | 50.0% | 83.0% | 547 |
| mid | 8000 | 343 | $0.147 | 36.5% | 91.8% | 260 |
| strong | no batching | 357 | $0.126 | 58.4% | 64.3% | 1513 |
| strong | 1000 | 357 | $0.127 | 62.0% | 68.5% | 1297 |
| strong | 2000 | 357 | $0.128 | 59.7% | 73.2% | 858 |
| strong | **4000 (default)** | 357 | $0.128 | 51.1% | 81.0% | 550 |
| strong | 8000 | 357 | $0.130 | 36.2% | 91.0% | 260 |

- Batching at 4000 costs 1.6 to 2.8% per solved task and changes no successes. It cuts history edits by two thirds
  and keeps the last three turns' reasoning 81 to 86% of the time instead of 64 to 69%.
- 8000 keeps more reasoning (91 to 93%) for another 1.6 to 4%, and weak loses 6 successes.
- Small thresholds (1000, 2000) lose more reasoning than no batching at all: they still edit often, and each edit
  lands later in the history, so more turns sit after it.

## Decision
Keep `batched_clearing` on at 4000. Its sim cost buys reasoning that the simulator does not price, and the models we
ship for keep their thinking now (adapter b733ae5). Please don't drop it on the round 4 verdict alone: real-model
run C4 has the 12000 arm that will price it. Suggestion for the lead's report: show "last 3 kept" beside cost for the
context flags, so a cost-only verdict on them reads as incomplete.
