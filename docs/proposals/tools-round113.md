# Tools round 113: say when a command failed because of the sandbox

From the ideas log part 4. In Cursor's agent sandboxing write-up, shell results that name the sandbox limit
behind a failure, and suggest asking, cut agent stops by 40% (eval gain not quantified). Boundary-Bench
(2608.02670) adds that most failures added by OS limits are silent: about 60% are timeouts, and 90.5% of the
denials are egress. Under bash_os_sandbox (round 81) a failed command looked like any other failure: a
traceback ending in "Read-only file system", "Name or service not known" or "No such file", with nothing saying
the sandbox caused it.

## What it does (harness/tools/sandbox.py + shell.py, new flag sandbox_failure_notes, default on)
For a bash command that ran inside the sandbox and failed (non-zero exit, or a read-only file system error), the
result gets one line naming the limit:
- read-only file system: everything outside the workspace and /tmp is read-only, so write inside instead;
- network off (network mode "none"): connect, resolve and route errors;
- a hidden secret path (the real home's .ssh, .aws, ... and bash_os_sandbox.hide): named and not readable;
- /proc of processes outside the sandbox.
Each line says this is a limit, not a fault in the command, that working around it is not the fix, and that if
the task needs it, the answer should say so for the user to decide. The full note comes once per kind per run;
after that, a short "Sandbox limit again (...)". Failures with other causes get nothing. Stat sandbox_explained.

## Evals (harness/tools/bench/sandbox_failures.py)
Real bash calls in sandbox mode "always", network "none" (with bash_egress_proxy off, since the sandbox keeps the
network for the proxy). Commands the permission policy refuses by their text never reach the sandbox, so the
risky step is done from a script.

| set | arm | sandbox failures naming the right limit | other failures wrongly noted |
|---|---|---|---|
| main (6 + 6) | before | 0/6 | 0/6 |
| main | round 113 | 6/6 | 0/6 |
| held-out (2 + 2) | before | 0/2 | 0/2 |
| held-out | round 113 | 2/2 | 0/2 |

The network cases need network "none", which never applies when the egress proxy is on. The full preset has an
allowlist, so in the preset only the read-only, hidden-path and /proc notes can fire. My first bench run
stripped proxy variables from the environment instead; that did nothing, since bash builds its own environment.

Suite OK (1 skipped), efficiency clean, 18-family ablation full vs -sandbox_failure_notes identical (138/162,
25.273, 3613 steps, 0 notes: no family runs bash in the sandbox and hits a limit).

## Limits
- Timeouts caused by blocked network are not explained (no error text to match).
- A hidden path is recognised only when the command names it; a script that reads it gets no note.
- Matching is on error text in English (C locale is set for bash, so this holds here).
