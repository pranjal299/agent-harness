# Planning workstream: decisions and the evidence for each

Numbers come from `docs/results/planning.md` (60 paired seeds per cell, simulated model, profiles weak / mid / strong) and the bugfix cross-check in `harness/planning/bench/crosscheck.py` (40 seeds). They test mechanisms under the SimModel's stated failure modes, not real-model effect sizes. Every experiment has an A/A row (the reference config run twice); all are 0 wins / 0 losses, so the bench is deterministic. All runs set PYTHONDONTWRITEBYTECODE=1 (see the stale-bytecode proposal on ws/tools). A live-model run (evals/run_live.py) is still owed before any of these are called final.

| flag | default | decision | evidence |
|---|---|---|---|
| `todo_gate` | on | keep on | Removing it drops the 10-item checklist task from 93/100/100% to 20/40/73% (all losses, p<0.001). |
| `todo_gate.max_refusals` | 4 | raised from 2 | At 2 the weak profile's repeated premature finishes exhaust the gate: 65% vs 93% (17 losses, 0 wins). Cost +$0.04/episode weak, +$0.00 strong. Bugfix cross-check neutral (27/35/35 vs 28/34/36 of 40). |
| `todo_gate.reset_on_progress` | on | keep on | A successful tool call since the last refusal makes the next claim a new one. Without it weak drops 93% to 72% (13 losses). The cap still stops a deadlock on an item that can't be done. |
| `completion_checklist` | off | keep off, use when there is no todo list | On top of the gate it adds nothing (93/100/100) and costs about $0.01. Without todos it lifts 8/35/68% to 23/62/92%. Skipped automatically when a task verifier exists. |
| `critic_review` | off | keep off | On top of the gate: 90/100/98%, 2 losses weak, 1 strong (false alarms). Without todos it lifts 8/35/68% to 15/53/82%, less than the checklist at higher cost. Worth a live-model test, since the sim critic's detection rate is an assumption. |
| `parallel_subagents` | on | keep on | Fan-out over 6 reports: 88/98/100% at 19 to 28 simulated seconds. Sequential sub-agents: 53/67/83%, +35 to 44 s. No sub-agents: 8/50/83%. |
| `backtrack` | on (round 2) | turned on, with two guards | Rewinds only when one tool failed the same way twice in the streak (`backtrack.require_repeat`), and finish refusals never count, since they carry the verifier's and todo gate's feedback. On the failing-start maze it wins at every anchoring level (anchor 0.10: 68/78/97% with it vs 37/43/55% without; anchor 0: 87% vs 80% weak) and costs less. On main's bugfix family with the stale-bytecode fix (PYTHONDONTWRITEBYTECODE=1) it is neutral: 60/60 everywhere either way. Round 1's "28 to 24 of 40" came from that bytecode noise. Without the finish guard, a rewind deleted the verifier's message and the weak model looped. |

Other findings:
- `keep_errors` off beats `keep_errors` on once error anchoring is strong (anchor 0.20: 27/35/45% vs 72/77/82%), but loses when there is no anchoring (anchor 0: 80/100/100% vs 72/77/82%). Backtrack keeps the lesson and drops the noise, so it wins at low anchoring too. This is a note for the context workstream, which owns `keep_errors`.
- `loop_detection` matters mostly through backtracking's absence: without backtrack, also removing loop detection costs another 10 points on weak at anchor 0.
- The bugfix family is saturated once the bytecode bug is fixed, so it can't separate planning configs; the planning bench families are the ones that do.
