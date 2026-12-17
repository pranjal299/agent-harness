# Tools round 70: write checks for slow-to-update services, and checks set in server config

## The problem
Round 66's `tool_verify_retry` checks a failed write with a read-only tool before resending it. Many real
services are eventually consistent: a write that landed may not show up in a list or search for a moment.
The check then reads "absent", the harness resends, and the write lands twice, the very thing round 66 was
built to stop. Second, the checks could be set only in `HarnessConfig.extra` with harness tool names, not
next to the server in the usual MCP config file.

## What it does
- `settle_s` on a check (or the default `tool_verify_retry.settle_s`): a number or a list of up to 5 waits.
  When the check does not show the write, the harness waits each interval and looks again before it calls the
  write absent; if a later look shows it, the model gets the usual "took effect, not sent again" success. The
  waits run on the agent's clock. Stats: verify_rechecks, verify_settled. Without settle_s nothing changes.
- An MCP server entry can carry its own pairs, with the server's own tool names:
  `"verify": [{"tool": "post", "check": "log", "expect": "{line}", "resend": true, "settle_s": [1, 2]}]`.
  mcp_config attaches each pair to its tool (`tool.verify_check`, which wins over the extra list), also for tools
  a server lists later. A pair whose check is missing or not read-only is dropped with a load warning. An
  untrusted server's read-only hints do not count, so its pairs are dropped too (mark it trusted to use them).

Code: harness/tools/retry.py, mcp_config.py (attach_verify), tests/fixtures/fake_mcp_flaky.py (FLAKY_LAG:
lines hidden from `log` for k reads). Tests: tests/test_tools_retry.py, 5 new (31 in all).

## Bench: harness/tools/bench/transient_retry.py --post-rate 1.0 --lag ...
200 tasks against the real flaky MCP server, every task with one post; 35% of calls hit an outage, half of
failed posts land anyway. Tasks done / duplicate posts, three model habits after an error (quit, retry once,
retry with p=0.224):

| Log lag (weights for 0,1,2,3 reads hidden) | verify (round 66) | settle [1, 2] |
|---|---|---|
| none | 175 / 200 / 185, 0 dup | 175 / 200 / 185, 0 dup |
| 50,30,20 | 160 / 184 / 170, 16-17 dup | 175 / 200 / 185, 0 dup |
| 20,30,30,20 (some lag past the last look) | 150 / 172 / 160, 26-33 dup | 172 / 196 / 182, 4 dup |

For reference: no verify ("on") 133 / 155 / 137; resend everything 150 / 165 / 156 with 46-53 duplicates.
Cost: mean simulated seconds per task 1.8-2.0 to 2.5-2.9 (a write that really failed now waits 3 s more before
the resend); turns unchanged.

## Ablation
full and -tool_verify_retry both 35/36 at cost 4.6760, 703 steps: unchanged, since no eval family configures checks.

## Notes for the lead
No core file changed. Inert without configured checks.
