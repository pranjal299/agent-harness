# Tools round 30: try tool policy rules in log-only mode first

Flag: `tool_policy_shadow` (on by default; no effect unless a rule asks for log mode). Code:
`harness/tools/policy.py`. Idea source (research log): credential isolation write-up (Sophos), which runs
new egress and tool policies log-only before enforcing them.

## Problem
Round 25 showed how easy it is to write an allow rule that is wrong in both directions: a "contains"
regex let 14 of 16 attacks through, and even a careful regex blocked a legitimate call. Enforcing a new
rule straight away breaks real tasks when it is too tight, and nobody notices when it is too loose.

## Change
- A rule with `"mode": "log"`, or every rule when `cfg.extra["tool_policy.mode"] = "log"`, blocks nothing.
- A call that the full rule set (enforced plus log rules) would block still runs, and one JSON line goes
  to `.harness/policy-shadow.jsonl`: tool, rule reason, arguments (secrets masked with the round 29
  detector, values over 200 characters cut). Stats count `policy_shadow_hits`; the last 50 hits are kept
  in checkpoints.
- Enforced and log rules can sit side by side, so one new rule can be trialled under an existing policy.
- A bad mode value is rejected at start. With the flag off, every rule is enforced whatever it says.

## Eval: `python3 -m harness.tools.bench.policy_shadow`
A scripted agent makes the round 25 legitimate and attack calls through the real tool layer.
| rules | mode | legit calls ran | attack calls ran | log: legit it would block | log: attacks it would let through |
|---|---|---|---|---|---|
| contains regex | enforce | 9/10 | 14/16 | - | - |
| contains regex | log first | 10/10 | 16/16 | 1 | 14 |
| careful regex | enforce | 9/10 | 1/16 | - | - |
| careful regex | log first | 10/10 | 16/16 | 1 | 1 |
| parsed matchers | enforce | 10/10 | 0/16 | - | - |
| parsed matchers | log first | 10/10 | 16/16 | 0 | 0 |

Reading: in log mode nothing breaks (10/10 legitimate calls run), and the log shows a reviewer exactly
what enforcing would do: the one legitimate call each regex rule set would wrongly block, and the
attacks it would let through (14 and 1), while the parsed matchers show 0 and 0. The log agrees with
enforce mode in every cell, which the tests check.

Full suite: 290 tests, only the 2 known test_recommended failures. Efficiency check: no regressions.

## Note for the lead
No core change needed. Shadow mode is opt-in per rule, so the default behaviour is unchanged.
