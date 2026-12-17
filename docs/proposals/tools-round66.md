# Tools round 66: check before resending a write (`tool_verify_retry`)

## The problem
Round 65 retries temporary failures (503, 429, connection reset) of read-only tools, but it never resends a
write, because an error reply does not mean the write failed: the effect may have landed and only the reply
was lost. The model is told "did not send it again; if it did not take effect, call it again". Models then
either give up (most of them, per arXiv 2612.08648) or resend blindly, which duplicates posts whose effect
landed. The ideas log entry for arXiv 2608.02645 (and the effect-ledger entry, "reconcile before retry") says
to check the state first.

## What it does
Flag `tool_verify_retry` (default on, inert until configured). For a write tool listed in
`extra["tool_verify_retry.checks"]`:

    {"tool": "shop__post", "check": "shop__log", "check_args": {}, "expect": "{line}", "resend": true}

when the write fails temporarily, or says it "may or may not have taken effect", the harness runs the check
tool (it must be read-only, or nothing is done) and looks for `expect`, filled from the call's arguments:

- found: the model gets a success result saying the write failed but the check shows it took effect;
- not found and `resend`: the harness sends it once more (after the retry-after or base wait), and if that
  fails too, checks again and tells the model it did not take effect and to call it again later;
- not found, no resend: the model is told it did not take effect and to call it again;
- the check fails or the template has a missing argument: the round 65 note stands.

Tool name globs work (`github__create_*`). Stats: verify_checks, verify_landed, verify_resent, verify_absent.
Code: harness/tools/retry.py (same middleware as round 65). Fixture: fake_mcp_flaky.py gained a read-only `log`
tool. Tests: 8 new in tests/test_tools_retry.py (26 total), including one end to end through a real stdio MCP
server.

## Evidence
harness/tools/bench/transient_retry.py, 200 tasks, real stdio MCP server, same tasks and outages per arm; a
failed post has a 50% chance its line was written anyway. Arms: off, on (round 65), unsafe (resend everything),
verify (round 66).

Half the tasks post (default):

| model habit | off | round 65 | unsafe | verify |
|---|---|---|---|---|
| quit: tasks ok | 55 | 146 | 160 | **176** |
| quit: duplicate posts | 0 | 0 | 30 | **0** |
| retry once: tasks ok | 115 | 167 | 175 | **200** |
| retry once: duplicate posts | 19 | 25 | 35 | **0** |
| p=0.224 retry: tasks ok | 70 | 151 | 165 | **181** |
| p=0.224 retry: duplicate posts | 6 | 8 | 31 | **0** |

Every task posts (`--post-rate 1.0`): quit 54 / 133 / 150 / **175**; retry once 116 / 155 / 165 / **200**;
p=0.224 61 / 137 / 156 / **185**; duplicate posts under verify 0 in every habit (unsafe: 46 to 53).
Cost: about 0.3 sim seconds more wait per task than round 65, no extra model turns.

Verify beats the naive "resend everything" arm on both counts: more tasks done and no duplicates, because it
never resends a write that landed and it resends one that did not. With a model that retries once after the
"did not take effect" note, every task succeeded.

Repo evals: suite 720 OK; efficiency check clean; ablation (6 families, mid and strong, 3 seeds) full and
-tool_verify_retry both 35/36, cost 4.6452, 703 steps (no repo eval has a flaky write tool, as expected).

## Limits
- Needs a read-only check tool per write tool, configured by the operator. Without one nothing changes.
- The check is a substring test on the check's output; an `expect` that is too short could match an older
  entry. Use a unique field (an id, a title) in the template.
- One resend at most. A write that keeps failing goes back to the model.
- Eventually consistent services may not show a landed write at once; the check would then call it absent
  and resend. A delay before the check is a possible follow-up (`check_delay_s`).

## For the lead
No core change needed. Recommended: keep on (inert without config). An MCP server config could later carry the
check pairs next to the server (`"verify": {...}`) so they live with the server definition.
