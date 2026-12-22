# Tools round 121: code_partial_effects

**Problem.** A run_code script that sends three invoices and then fails reports only the error. The model fixes the
script and runs all of it again, so the first invoices go out twice. "Agent Recovery Gone Wrong" (arXiv 2611.31554,
ideas log) counted 145 partial executions in 13,988 AppWorld runs, harm in 24.6% of them, about two thirds
duplicates. The effect ledger only catches exact repeats; a rerun usually changes an argument (a fixed amount or note).

**Change.** `harness/tools/partial.py`, flag `code_partial_effects` (on by default). While a run_code script runs, each
call to a tool with outside effects (the ledger's guarded tools) is recorded. If the script fails, its error gets a
note: the calls that went through, in order, then those whose outcome is unknown, and "run only the rest, or check
those records first". A failed write counts as unknown unless its error says the service refused it (4xx, invalid,
refused connection, rate limited). Reads and refused writes are not listed; a clean script gets nothing. Up to 12
calls are named; past that the first and last 6 with the count between. Nothing changes outside run_code.

**Bench** (`python3 -m harness.tools.bench.partial_effects`): real code-mode scripts against simulated services, a
failure injected partway, then a simulated agent reruns with a changed argument.

| set | rerun all (off) | check records first (off) | uses the note (on) |
|---|---|---|---|
| dev, 9 scripts | 36 duplicates | 2 duplicates, 8 reads | 0 duplicates, 4 reads |
| held-out 1, 7 scripts | 13 | 3, 4 reads | first run: 1 duplicate; after fix: 0, 2 reads, 1 asked |
| held-out 2, 6 scripts (written after the fix was made, before it was run; run once) | 12 | 4, 4 reads | 0, 2 reads, 1 asked |

No targets missed in any arm. Note accuracy (went-through list equals what the services recorded): dev 8/8, held-out
1 first run 4/5, then 5/5, held-out 2 5/5. Reads named: 0. Notes on clean scripts: 0.
The held-out 1 miss was an Envoy "upstream connect error or disconnect/reset before headers" that had landed and was
not recognised as unknown; the fix flipped the default (unknown unless clearly refused). "Asked" = an unknown write on
a service with no list tool, which the agent leaves for the user instead of resending.
"Check records first" is the best an agent can do without the note; it still duplicates where a service has no list
tool and spends a read per service.

**Checks.** Suite 1,122 OK; efficiency clean; 18-family ablation full vs -code_partial_effects identical (138/162,
cost 25.273, 3,613 steps, 0 notes: the families have no failing scripts with writes); tools_catalog identical.

**Limits.** Simulated services and agents; no real-model run. Ordering for the gap in long lists assumes the script
writes in loop order. Writes through bash (curl) inside a script are not seen.
