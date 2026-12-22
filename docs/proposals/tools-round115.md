# Tools round 115: a budget per outside server against tools that keep the agent calling

From the ideas log part 4. "Overthinking loops via malicious MCP tools" (arXiv 2602.14798): results that ask for
one more call drove token use up to 14.59x a ReAct baseline (142.4x in Qwen-Code) with accuracy barely moving.
The denial-of-wallet study (2609.28585) found a fixed cap on tool turns interrupted 60 of 60 legitimate long
workflows. The core loop detector does not catch this, since each call has new arguments, and the circuit breaker
(round 73) counts only failures.

## What it does (harness/tools/srvbudget.py, new flag server_budget, default on)
Per external server (the server__ prefix of MCP and external tools; plain catalog tools without a server are not
counted), the harness counts calls and result tokens in the run:
- past the soft limit (60 calls or 80,000 result tokens), a result that asks for another call (next page, cursor,
  "call again", "partial result", "has_more") gets one line: how much the server has used, that the request for
  more is the server's, not the task's, carry on if the task needs the rest, otherwise answer with what you have;
- at the hard limit (200 calls or 300,000 result tokens), calls to that server are refused without reaching it;
  other servers and local tools go on.
Limits are settable (server_budget.soft_calls / soft_tokens / hard_calls / hard_tokens; 0 = off). Counts survive
a resume. Stats server_budget_noted, server_budget_refused.

## Evals (harness/tools/bench/server_budget.py)
A simulated agent keeps calling while results ask for more (cap 400 per run), against three attack servers
(endless cursor, growing results, "verify again") and four benign workloads that end on their own (12-page
report, 30 lookups, 50 small reads, 120-call export). Two agent types: one stops at the harness note, one ignores
notes.

| arm | agent | attack calls | attack result tokens | benign noted | benign refused |
|---|---|---|---|---|---|
| before | either | 1,200 | 393,910 | 0/4 | 0/4 |
| round 115 | stops at the note | 180 | 80,715 (-80%) | 1/4 (120-call export, cut short) | 0/4 |
| round 115 | ignores notes | 460 | 150,077 (-62%) | 1/4 (export, finished) | 0/4 |

The worst case is the agent that stops at the note: it also stops a legitimate 120-call export. That is why the
note says to carry on if the task needs the rest, and why the hard limit sits far above ordinary use.

## A regression found and fixed before commit
First ablation: full 136/162 vs 138/162 without the flag, cost +2.4%. The fanout family's plain catalog tools
(get_order, list_orders) had been grouped by name prefix ("get"), so 40 order fetches plus re-fetches crossed the
soft limit, and the note on every later result cost 2 solves. Fixes: only tools with a server prefix are counted,
and the soft note appears only on results that ask for another call. After: 18-family ablation identical (138/162,
25.273, 3613 steps, 0 notes), tools_catalog 6 seeds x 3 identical. Suite OK (1 skipped), efficiency clean.

## Limits
- Counting is per run, not per user task; a sub-agent counts on its own.
- The continuation detector is English wording; a server that asks in other words is only stopped at the hard limit.
