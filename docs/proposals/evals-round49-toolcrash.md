# Evals round 49: toolcrash, the family lead round 53 asked for (tool_crash_as_error)

toolcrash (evals/tasks/toolcrash.py, an extra family, targets tool_crash_as_error) has an outside client that raises
mid-run. Read kind: stock_level raises ConnectionResetError on its first 1 or 2 calls, then answers. Write kind:
order_place stores the order and then raises TimeoutError, so the call failed but the order exists; order_lookup
lists a product's orders, and a second order fails the run.

Simulated model (assumptions): it retries a failed read; after a failed write it checks order_lookup when it sees
the harness's "may or may not have had effects" warning (heeded with prob. 1 - p_hallucinate), otherwise it places
the order again. The oracle always checks.

Results (simulated, 360 runs a config; evals/data/toolcrash_seeds_*.md):

| config | seeds 0-119 | seeds 1000-1119 |
|---|---|---|
| recommended | 78% (read 91%, write 64%), 52 second orders | 76% (read 94%, write 58%), 55 |
| -tool_crash_as_error | 0%: every run ends at the first crash | 0% |
| minimal | 0% | 0% |

The 76-78 points without the flag hold by construction (the crash ends the run); the useful number is what is left.
About 30% of write runs (52-55 of 180) place a second order: the warning is in the error, but a model that misses it
resends, and the effect ledger does not stop it, because a call that raised was never recorded as done.

Candidate for ws/tools or the lead (not built here): treat a write that raised under tool_crash_as_error as an
effect of unknown outcome in the ledger, so an exact resend of it is held with "check first" until a read-only call
on the same service has run (the idempotency-ledger line in the ideas log: proposed / requested / confirmed /
unknown, reconcile before retry). On this family that would turn the second orders into a refused resend and a
lookup; the arm is ready to measure it.

Grader audit: clean on toolcrash and on all families (0/420 false passes, 0/224 false fails). The audit's call log
now records a call that raises as well as one that returns, so its gold replay keeps an effect made before a crash;
before, the write kind's replay lost the order and failed.

## Update, evals round 51 (after lead round 55's retry_safety fix)

Rerun on the round 55 code, both seed sets (evals/data/toolcrash_retry_seeds_*.md), 360 runs a config:

| config | seeds 0-119 | seeds 1000-1119 |
|---|---|---|
| recommended | 80% (write 70%), 37 second orders | 80% (write 66%), 38 |
| -retry_safety | 78% (write 64%), 52 | 76% (write 58%), 55 |
| -tool_crash_as_error | 0% | 0% |

retry_safety is now worth +2.8 [+1.1, +5.0] and +3.6 [+1.4, +6.4] points, second orders down about 30% (52 to 37,
55 to 38), the same size as the lead's gate and held-out runs. The rest comes from the sim model resending after the
one-time hold note. toolcrash now also targets retry_safety, since the 2-seed map shows no change there.
