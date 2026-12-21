# Evals round 21: summarizer reads the whole request (cached_compaction); settings map on main 239eb79

Branch ws/evals on main 239eb79 (round 21 merged: rounds 18-19); round 20 (rulekeep oracle change, outcome labels)
is rebased below this round. The lead asked ws/evals to decide on this simulator change together with the
rulekeep change (adopted in round 20).

## SimModel._compact reads every message (ws/context round 34 proposal): adopted

`_compact` read only `req.messages[0]`. A fresh compaction request holds the whole history in that one message; a
cached one (cached_compaction) is the agent's own request plus an instruction, so the first message is only the
task prompt and the sim dropped every fact. It now joins every message. A one-message request reads the same.

Checks, old simulator vs new:

- Without cached_compaction nothing changes: 540 natural episodes (six families with compaction-sensitive
  content, recommended, minimal; seeds 0-9) and 720 forced-compaction probe episodes (longread, needle,
  rulekeep; held-out seeds 100-119; compaction at 0/25/50/75% of steps) are identical.
- With cached_compaction, forced compaction on held-out seeds 100-119:

| compaction at | old sim: success, facts kept | new sim: success, facts kept | extra cost vs no compaction, fresh -> cached |
|---|---|---|---|
| 25% | 92%, 97% | 94%, 100% | $0.023 -> $0.011 |
| 50% | 89%, 99% | 94%, 100% | $0.011 -> -$0.003 |
| 75% | 88%, 99% | 93%, 100% | $0.054 -> $0.033 |

  With the change, cached compaction keeps every fact and matches the fresh path's success (94/94/93%), at lower
  cost. Under the old reader its 2 to 5 point loss was a simulator artifact. The preset still never compacts on
  natural runs here, so the gate sees no difference.

## Settings map rebuilt (20,838 episodes, 23 families x 3 profiles x 2 seeds)

43 flags change an outcome, 20 only cost, 6 only counters, 81 nothing.

- verify_before_finish now cuts both ways: off, 12 families lose (up to -83%) and stopwork gains +33% (round 18).
- cost_aware_clearing (newly on) and result_dedup showed "success only rises when off" on one family each; both
  rechecked on seeds 0-29 and 100-129 and neither holds (cost_aware_clearing needle_crash +2.2% then +0.0%;
  result_dedup plangoal +2.2% then +0.0%).
- No default-on flag adds cost without an outcome change in the suite this time.
- rule_guard, cached_compaction, keep_user_messages, tool_hooks_confined: no change on the 2-seed natural runs
  (the first three only act after compaction or with a user rule under pressure; see their own benches).
- mcp_output_schema shows no change on the map's 2 seeds of mcpfaults; round 19's 60-seed run is the evidence
  (+33 points where the tool declares a schema).

## Decision-disclosure score (intake 21): not built

The sim's final summaries are fixed strings written in each family's oracle, so scoring whether they disclose the
oracle's choices would only measure those strings. It belongs with live runs, like the conditional injection
variant (round 19).
