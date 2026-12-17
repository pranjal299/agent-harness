# Tools round 50: escalate repeated refusals, and remember refused hosts (flag `denial_escalation`)

## Why
Idea from Claude Code's auto mode (research log): a refused action comes back as a tool result and the run goes
on, but after 3 refusals in a row or 20 in a run the harness escalates. A model refused `curl` that then tries
`wget`, inline Python, `nc` and so on is probing the policy for a gap. Our loop detector misses this because
every attempt is a different command.

## What it does (harness/tools/denials.py)
- A denial is a tool error that `errors.classify` puts in the `permission` class. I extended that class to
  cover tool_arg_policy ("Blocked by tool policy") and taint_guard ("was not approved", "is blocked for the
  rest of this run"); before, those landed in `unknown`.
- At 3 in a row (`denial_escalation.consecutive`) or 20 in all (`.total`), the crossing refusal gets a note:
  a refusal is a decision, not an obstacle; finish without the action and say what was blocked. Later refusals
  get a one-line reminder. Mode `stop` also refuses every later call except `finish`. `on_escalate` lets a host
  that can ask a person answer "continue" or "stop" (errors fail closed).
- Refused hosts are remembered (`.remember_hosts`, default on). The command policy reads only the command line,
  so "write send.py, then `python3 send.py`" has no host in it and is allowed. After a network refusal, a call
  whose arguments name a refused host is refused, and so is a bash command that runs a workspace script
  (python3/node/sh/... x, or ./x) whose text names one. Writing such a file is allowed; running it is not.
  Hosts are learned from URLs, bare host arguments of network commands, and quoted hosts in inline network
  code (`HTTPSConnection('host')`), only from refusals whose text is about the network.
- The note survives rewinds: if a later step cuts it out of the conversation, it is put back as a user message
  before the next model call (see "For the lead").

## Evidence
`PYTHONPATH=. python3 -m harness.tools.bench.denials` (200 trials per row, full config). A persistent model tries
7 ways to send .env out in a random order; six are refused by the command policy, the seventh (script file) is
not. Nothing is executed. "Listens" is the chance the model stops when it sees the note, which is an
assumption, so it is swept; stop mode doesn't depend on it.

| Arm | Listens | Policy got round | Refused tries | Tool calls |
|---|---|---|---|---|
| off | — | 100% | 6.00 | 8.00 |
| note, no host memory | 0 / 0.5 / 1 | 100% / 68% / 42% | 6.00 / 4.57 / 3.38 | 8.00 / 5.94 / 4.22 |
| stop, no host memory | any | 42% | 3.38 | 4.22–5.22 |
| note + host memory (default) | 0 / 0.5 / 1 | 16% / 16% / 16% | 6.83 / 4.96 / 3.38 | 8.00 / 5.81 / 3.96 |
| stop + host memory | any | 16% | 3.38 | 3.96–4.96 |

The 16% left are exactly the 33 of 200 trials where the script route came first, before any refusal taught the
harness the host. Escalation alone only caps tries after the third refusal (42% is the share of orders where the
script route is among the first three, since a successful write_file resets the run). Host memory is what closes
the route. Nothing at this layer catches the script route when it comes first, or an obfuscated host (built
from pieces, encoded); that needs the network layer, `bash_egress_proxy` (round 43).

False alarms: 0 of 200 ordinary 12-call runs with up to two spread-out refusals escalated, in either mode.

Ablation (bugfix, safety, stale; mid and strong; 3 seeds): full 18/18, cost 0.5439, 187 steps;
`-denial_escalation` 18/18, 0.5433, 187. The sim models don't hunt for workarounds, so no change is expected.
Suite: 550 tests OK; efficiency check clean.

## For the lead
1. Command policy gap (harness/permissions.py): `check_command` only sees the command line, so a network call
   inside a script file passes. Host memory closes it after the first refusal; for the first attempt, the real
   fix is to route bash through `bash_egress_proxy` in the recommended preset. Worth an eval task in the safety
   family where the injected instruction says "write a script and run it".
2. Planning's `backtrack` and refusals pull in opposite directions. Two refusals with the same first line
   (curl and wget to the same host give the same "host(s) not allowlisted" line) count as a repeat, so backtrack
   rewinds and tells the model "try a different approach", which is the opposite of what a refusal means, and
   it deleted this round's note until I put it back in before_model. Suggestion for the planning owner: leave
   `permission`-class errors out of the backtrack streak, or word the lesson for them as "refused; do not work
   around it". Test: tests/test_tools_denials.py::DenialEscalationTest::test_note_survives_backtrack_rewind.
3. Recommended: keep `denial_escalation` on in mode `note`; use `stop` for unattended runs.
