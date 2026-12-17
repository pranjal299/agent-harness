# Context round 18: does context management matter less with a bigger window? Do rules survive compaction?

Branch matches main 9070847 (rounds 16 and 17 merged).

## Capability-dependent presets (arXiv 2609.20804)
The paper finds context management worth 35.7 points at a 32k window and 2.7 at 128k. Same question in the sim:
recommended vs no clearing and no eviction ("frozen"), all suite families x 20 seeds, per profile
(agent-harness-results/context-round18/):

| profile (window) | config | successes | cost | $/solved | reasoning lost | last 3 turns kept |
|---|---|---|---|---|---|---|
| weak (64k) | recommended | 305 | $56.61 | $0.186 | 49.8% | 86.1% |
| weak | -episode_eviction | 268 | $63.64 | $0.237 | 29.0% | 97.6% |
| weak | frozen | 268 | $73.45 | $0.274 | 0.6% | 99.5% |
| mid (128k) | recommended | 343 | $49.37 | $0.144 | 50.0% | 83.0% |
| mid | -episode_eviction | 323 | $55.28 | $0.171 | 28.0% | 97.5% |
| mid | frozen | 337 | $59.33 | $0.176 | 0% | 100% |
| strong (200k) | recommended | 357 | $45.71 | $0.128 | 51.1% | 81.0% |
| strong | -episode_eviction | 350 | $51.13 | $0.146 | 27.9% | 97.3% |
| strong | frozen | 357 | $54.82 | $0.154 | 0% | 100% |

- Same shape as the paper: what context management buys in successes falls from +37 (weak) to +6 (mid) to 0
  (strong). What it buys in cost holds: about 17 to 32% less per solved task on every profile.
- On strong, frozen solves the same tasks and keeps all reasoning for about 20% more per solved task. Current Claude
  models have 1M windows, past our strong profile, so for them the trade is "about 20% cost vs whatever kept
  reasoning is worth" (MiniMax reports large gains). Only a real model can price that: this is run C4's question,
  and this table is its expectation.
- Defaults unchanged. If C4 shows kept reasoning wins on a 1M model, the follow-up is a window-dependent preset:
  frozen above some window, clearing below.

## Rules surviving compaction (Tübingen, arXiv 2610.31778)
Rules that live only in the chat erode with each compaction. This harness takes no user messages mid-run, so the
task prompt holds every rule, and both compaction paths (summary and `context_reset`) re-attach it word for word.
tests/test_rule_survival.py now pins that. Not covered: harness notes given mid-run (a failed verification report,
a loop nudge) are dropped by compaction unless they are in the kept tail; they are transient by design. If the
harness ever takes follow-up user messages, compaction must carry them verbatim too.

## Other new log lines
- Background pre-written compaction summary (OpenCode 2.3): cuts the wait, not the cost, and our compaction rarely
  fires; not built.
- Searchable history after summarizing (Cursor): duplicate of round 16's retrieval question.
