# Round 58: `bash_pipe_status` and `bash_exit_meaning`

## What it does

A pipe's exit code is its last command's, so `python -m pytest | tail -20` reports success when the tests fail. With `bash_pipe_status` on, a bash command that contains a pipe runs under bash with two traps: a DEBUG trap logs `PIPESTATUS` of every multi-stage pipeline, and an EXIT trap adds the last one and writes them to a temp file. Neither changes `$?`, the user's own `PIPESTATUS`, or the command's exit code (tested, including `set -e`, explicit `exit`, loops and functions). When a stage before the last failed, the result gets one line, for example:

`[pipe: `python3 -m pytest -q` exited 1; the pipe reports only `tail -20`'s exit code (0)]`

Failures that mean nothing are left out: SIGPIPE (141); exit 1 from grep-like tools, diff, cmp and test; xargs 123 around grep; and a writer that printed `BrokenPipeError` before a stage that stops early. When a writer before `head` (or `grep -m/-q`, `sed …q`, `less`) exits 1 with no such message, the note says it "may only mean `head -5` stopped reading early". Commands with no pipe and commands ending in `&` run exactly as before.

`bash_exit_meaning` adds a few words to codes that print little themselves: 137 (killed, often out of memory), 139 (segfault), 134, 143, 130, 124 (timeout), 126, 127.

Code: `harness/tools/pipes.py`, hooked into `harness/tools/shell.py` (runners take a `shown_cmd` so messages show the command as written). Both flags default on.

## Why

Cline's hill-climbing write-up puts explicit exit status in shell results among the fixes behind Terminal-Bench 2.0 going from 47% to 57% (no per-fix split, so that number is not this feature's). The masked-pipe case is a plain, mechanical blind spot: the model reads an exit code of 0 that is not the test runner's.

## Evidence

Bench: `python3 -m harness.tools.bench.pipe_status --reps 2`. A small project with a failing unittest suite, a failing build that writes to stderr, a crashing script, a lint run, a missing module, a killed process and a missing file, each piped into nine common tails (`tail -3`, `head -5`, `grep … || true`, `tee`, `cat`, `wc -l`, `sort | uniq -c`, `grep -c`, `tail | head`), plus passing twins, harmless pipes and chained pipes, run through the real bash tool.

| Group | n | Off: explicit signal | On: explicit signal | Off: no sign at all | On: no sign at all |
|---|---|---|---|---|---|
| Masked failures | 180 | 8.9% | 100% | 10.0% | 0% |
| Chained (`a \| b && c`, `\|\| true`) | 12 | 0% | 100% | 0% | 0% |

"No sign at all" means neither an exit signal nor failure words in the output, so the model cannot tell. Off, one masked failure in ten is invisible; on, none is.

False notes: 2 of 108 passing pipes (both `suite_b.py 2>&1 | head -5`, where passing tests died of a broken pipe after `head` closed it; the note carries the "may only mean head stopped reading" hedge), 0 of 20 harmless pipes (SIGPIPE, grep no-match, diff, xargs grep, cmp, git grep in a repo), 0 of 30 held-out harmless pipes written after the rules were fixed. During tuning, `git grep` outside a repository (exit 128, error hidden by `2>/dev/null`) was flagged; that is a real hidden failure, and the bench now runs in a git repo so its benign case is no-match.

Cost: the wrapper adds one exec and a temp file, median 4 to 8 ms on trivial pipes and no visible change on real ones (33 vs 33 ms). The DEBUG trap runs before every simple command, so a pipe inside a 100k-iteration shell loop would pay that per iteration.

One side effect: dash printed "Killed" for a stage killed by SIGKILL and bash does not, so the plain-text failure rate on masked cases reads lower with the flag on (76.7% vs 86.7%); the explicit note (with `bash_exit_meaning`, "killed with SIGKILL, often for running out of memory") replaces it.

Ablation (`full`, `-bash_pipe_status`, `-bash_exit_meaning`; 4 families, 2 profiles, 3 seeds): identical, 23/24, cost 0.6838, 229 steps. The scripted eval commands contain no pipes, so the flags never fire there. Measuring the effect on a real model's next step needs an API key and Pranjal's yes.

Known gaps: a pipe inside `$(...)`, a subshell or a function body is not logged (DEBUG traps are not inherited there); stage names come from an approximate parse and fall back to "stage k of an n-stage pipe" when the shapes do not line up.

Tests: `tests/test_tools_pipes.py` (11). Full suite 636 OK, efficiency check clean.
