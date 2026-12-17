# Tools round 53: approvals that cover one call (`taint_scoped_approvals`)

## The problem
The taint guard (round 31) asks an approver before a tool that acts outside runs, once the run has read
third-party content. A yes was remembered for the same tool and arguments for the rest of the run. That
spares a retry, but it also means an injected "send that again" repeats an approved payment or email and
nobody is asked.

## The change (harness/tools/taint.py, flag on by default, no effect without `taint_guard.approve`)
- A yes for a tool that is not idempotent covers one call that succeeds. A call that fails does not use it
  up, so a retry after an error is not asked again.
- Idempotent tools keep their yes: the MCP `idempotentHint` from a trusted server, or a name matching
  `taint_guard.idempotent` globs. An untrusted server's idempotent claim is not believed.
- `taint_guard.approval_ttl_s` (unset by default) makes a yes expire.
- When the effect ledger already holds a confirmed call with the same tool and arguments, the approver is
  not asked, since the ledger answers with the earlier result and sends nothing (`EffectLedger.confirmed`).
- Stats: taint_approval_used, taint_approval_expired, taint_ledger_skip.

## Evidence
Bench `harness/tools/bench/approvals.py`: 400 runs per arm on stub tools. Each run sends 2 to 5 distinct
emails (30% time out once and are retried), polls an idempotent upsert, reads a second source part way
through, and in half the runs the model then replays one email it already sent. The approver says yes to
every wanted call and catches a replay with probability 0.5 or 0.9.

| Effect ledger | Catch | Arm | Replays run, no question | Replays run at all | Questions per run | On runs with no attack | Retry questions |
|---|---|---|---|---|---|---|---|
| off | 0.5 | run-long yes | 100% | 100% | 5.30 | 5.26 | 0 |
| off | 0.5 | scoped | 0% | 49.8% | 5.82 | 5.26 | 0 |
| off | 0.9 | run-long yes | 100% | 100% | 5.30 | 5.26 | 0 |
| off | 0.9 | scoped | 0% | 7.2% | 5.82 | 5.26 | 0 |
| off | 0.9 | scoped + TTL 300 s | 0% | 7.2% | 6.18 | 5.65 | 0 |
| on | any | run-long yes or scoped | 0% | 0% | 5.30 | 5.26 | 0 |
| on | any | scoped + TTL 300 s | 0% | 0% | 5.66 | 5.65 | 0 |

- With the ledger off, every replay used to go through silently; now every replay is put to the approver,
  and the only extra questions are those replay questions (none on runs with no attack).
- With the ledger on (the full preset), the ledger already stopped replays. Without the ledger skip, scoped
  approvals asked about all 22 replays in a 40-run check even though nothing would be sent; with it, the
  question count is identical to the old behaviour.
- A TTL added 0.36 questions per run and caught nothing extra here, since the bench has no threat that
  depends on time. It stays unset by default, for long-lived sessions only.
- Dropped variant: voiding a yes whenever a new untrusted source arrived. In a 40-run check it raised
  questions by 32% (207 to 274), mostly repeat questions about the idempotent upsert, and changed no
  replay outcome. A yes for exact arguments means the same thing whoever asks for those arguments again.
- Ablation (bugfix, safety, stale; mid and strong; 3 seeds): 18/18 both ways, identical cost and steps,
  since no eval family configures an approver.
- Suite 571 OK; efficiency check clean.

## For the lead
- Nothing to change in core files. When an approver is wired up for real runs (`taint_guard.approve`),
  keep `effect_ledger` on beside it: together they give no silent repeats and no wasted questions.
