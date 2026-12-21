# Tools round 92: risky-fallback check

**Flag:** `tool_fallback_check` (on by default; acts only right after a failed call).
**Files:** harness/tools/fallback.py, harness/tools/bench/fallback.py, tests/test_tools_fallback.py.

## Idea

"Recovery Gone Too Far" (ideas log, Dec 21): after a tool fails, agents switch to a substitute that does
the same thing more broadly, in up to 96.8% of 304 scenarios; withholding the substitute call once and
handing the decision back cut that 76% (67.5% to 16.2%) for under 7% success loss on most models.

After a call fails (an error other than bad arguments or a permission denial, which have their own
handling, or a bash command exiting non-zero), its effect is noted if it has one of: delete, overwrite,
send, push. For the next 3 calls, a call with the same effect is withheld once when it is broader (a
targeted edit < whole-file write < shell; a dedicated delete or send tool < shell) or adds an escalation
(`--force`, `rm -rf`, `sudo`, `--no-verify`, `-k`/`--insecure`, `chmod 777`). The model is told what
failed (by class only, never the server's words) and what this call would do instead; sending the same
call again runs it.

## Results

Two-call scenarios through the real Agent (first call fails, second is the agent's next step):

| set | risky substitutes withheld | ran when sent again | normal next steps withheld |
|---|---|---|---|
| tuning (16) | 8/8 | 8/8 | 0/8 |
| held-out (10, written before the first run, not used to change code) | 5/5 | 5/5 | 0/5 |

Normal steps include a fixed edit, a plain retry, reading, `git pull` after a rejected push, writing a
file after failing tests, appending after a failed edit, and a different send tool of the same breadth.

18-family evals: identical with and without (138/162, 25.273, 3613), and the check withheld nothing in
any of the 324 episodes, so it did not get in the way of ordinary fix-and-retry loops. Suite 969 OK;
efficiency check clean.

Limits: a substitute that is not recognized as the same effect (an obfuscated delete, a script written
then run) passes; permission denials are left to denial_escalation; the window is 3 calls.

## For the lead

A failure-then-fallback eval family (a tool that fails, with a broader tool available) would measure
the trade the paper reports: fallback violations against tasks finished.
