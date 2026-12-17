# Tools round 12: effect ledger (calls with outside effects are not repeated by accident)

Idea from the research log (2026-12-17, security and reliability watch): durable agent
workflows need idempotency keys and an effect ledger before they need checkpoints; tools that
cannot be repeated should run at most once.

## The gap

The agent writes its checkpoint after each turn. If the process dies after a tool with an
outside effect ran but before that checkpoint, the resumed run does not know the call
happened, and the model makes it again: a second invoice sent to the customer. Without
checkpoints the restarted run replays everything, so draft invoices pile up.

## The switch: `effect_ledger` (harness/tools/ledger.py, on by default)

For MCP tools and catalog tools that are not read-only, every call is written to
.harness/effects.jsonl (fsynced) as requested, then confirmed with its result, or failed. The
key is the tool name plus its arguments. A later call with the same key in the same task:

- confirmed: not run again; the earlier result comes back with a note saying so;
- requested with no outcome (died mid-call): refused once with a note to check whether it
  took effect; the same call after that note runs.

Scoped to the task prompt, expires after 6 hours (`effect_ledger.ttl_s`), cleared when the run
finishes. Skipped for read-only tools, workspace tools, names in `effect_ledger.exempt`, and
tools a trusted MCP server marks idempotentHint (mcp.py now records the hint; round 10's rule
that hints count only from trusted servers applies). The wrapper sits on the tool itself, so
direct calls, call_tool and run_code scripts are all covered.

## Bench: harness/tools/bench/crash_effects.py

The invoice task, 20 seeds x 3 profiles, with the process killed once and restarted.
(The before_ckpt crash needs a checkpoint, so it has no "no checkpoint" rows.)

| crash point | config | success | billed twice | extra invoices | repeats stopped | unknown-outcome notes | crash fired | mean cost $ |
|---|---|---|---|---|---|---|---|---|
| model_call | checkpoint, no ledger | 52/60 | 0 | 0 | 0 | 0 | 60 | 0.0301 |
| model_call | checkpoint + ledger | 52/60 | 0 | 0 | 0 | 0 | 60 | 0.0301 |
| model_call | no checkpoint, no ledger | 44/60 | 0 | 27 | 0 | 0 | 60 | 0.0335 |
| model_call | no checkpoint + ledger | 44/60 | 0 | 0 | 27 | 0 | 60 | 0.0335 |
| before_ckpt | checkpoint, no ledger | 0/60 | 58 | 0 | 0 | 0 | 58 | 0.0339 |
| before_ckpt | checkpoint + ledger | 58/60 | 0 | 0 | 60 | 0 | 58 | 0.0340 |
| mid_call | checkpoint, no ledger | 2/60 | 38 | 0 | 0 | 0 | 40 | 0.0286 |
| mid_call | checkpoint + ledger | 2/60 | 38 | 0 | 0 | 38 | 40 | 0.0303 |
| mid_call | no checkpoint, no ledger | 9/60 | 31 | 35 | 0 | 0 | 40 | 0.0324 |
| mid_call | no checkpoint + ledger | 10/60 | 30 | 0 | 35 | 31 | 40 | 0.0338 |

- **Crash after the send, before the checkpoint:** without the ledger 58 of 60 episodes billed
  the customer twice (0/60 success). With it, 0 double billings and 58/60 success.
- **Restart without checkpoints:** the ledger stopped 27 duplicate draft invoices.
- **Crash inside the send call:** the ledger cannot know whether the invoice went out. It
  refuses once and asks the model to check; the simulated model just retries, so double
  billing stays (38 vs 38). A real model needs a lookup tool and the habit of using it; the
  note is there for that. This is the honest limit of the idea.
- Crashes at a model call (the existing crash evals) are unchanged.

Normal evals (tools_catalog, catalog, needle_crash, planfan; 20 seeds x 3 profiles): identical
with and without the ledger, 0 wins and 0 losses. Efficiency check passes.

## Known limits

- A task that really needs the same call twice with identical arguments gets the earlier
  result the second time. Add the tool to `effect_ledger.exempt`, or vary the arguments.
- If a finish is refused by another check after the ledger saw it, a crash right after that
  would start the ledger fresh.

## For the lead and ws/evals

- The checkpoint could be written before tool execution as well as after (with pending calls),
  which would also close the mid-call case for workspace tools; that is a core change.
- A crash-after-effect family in evals/ would keep this covered; the bench here can be moved.
