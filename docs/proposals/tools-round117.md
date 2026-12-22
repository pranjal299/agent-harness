# Tools round 117: say when a shell command asked for input it never got

From the ideas log part 5: RECEIPT (arXiv 2611.01930) found 7 of 8 harnesses run commands with input closed, and
11.5% of commands that ask a question exit 0 without acting; a notice naming the program, its question and whether
it stopped cut false successes from 34 to 9 over 225 runs (a one-line notice: 20). Our bash runs with stdin closed
too. Of the 14 prompting commands in this round's bench, 7 exit 0 having done nothing (rm -i, rm -ri, a shell
`read`, node readline, perl, ruby, a script whose default is "no").

## What it does (harness/tools/inputwait.py, new flag bash_input_notes, default on; one call added in shell.bash)
After a bash call, the last output line (before the exit-code line) is checked for a question: [y/N] and similar
choices, (yes/no), [y]es, "Are you sure ...?", "continue/overwrite/remove/descend/... ?", Password:, Press Enter,
"Enter/Select ...:", numbered choices, "? Name:" style prompts. Anywhere in the output, an end-of-input error from a
read (EOFError, read: EOF, not a tty, unzip's "EOF or read error") also counts, and then the printed prompt is
quoted rather than the source line in a traceback. One note follows, inside the bash result: the program, the
question, the exit code (with "check whether it did the step" when it is 0), and how to give the answer in the
command, or to ask the user first when the step needs their approval. Nothing is re-run.

Not noted: printers (cat, grep, echo, head, sed, git log/show/diff ...), output whose last line is structured data
({, [, ", <), questions earlier in the output, and commands whose input is piped or redirected in (a prompt left
last is then usually one that was answered). Stat bash_input_notes.

## Evals (harness/tools/bench/bash_input.py, every command run for real)
| set | prompting commands noted | harmless commands noted |
|---|---|---|
| dev (patterns written on it) | 8/8 | 0/7 |
| held-out, first run | 4/6 (missed rm -ri, unzip) | 1/4 (a JSON line holding "Are you sure?") |
| held-out after fixes | 6/6 | 0/4 |

False "done", simulated agent that counts exit 0 as done unless noted, and re-runs with the answer piped in when
noted: dev off 2 claimed, 2 not done, 0 reached / on 5 claimed, 0 not done, 5 reached; held-out off 4 claimed, 4 not
done / on 6 claimed, 1 not done (rm -ri needs more than one answer), 5 reached. Together: 6 false claims of 14 to 1.

## Checks
Suite OK (1,098 tests, 1 skipped). Efficiency: no regressions. 18-family ablation full vs -bash_input_notes identical
(138/162, 25.273, 3613 steps, 0 notes).

## Limits
- Pattern list is English and finite; a prompt in other words, or one that bash's `read -p` hides when input is not
  a terminal, is caught only through an end-of-input error or not at all (confirm.sh in the bench prints its own
  question with printf).
- With input piped in, a second unanswered question (rm -ri) is not noted.
- The suggestion to pass --yes could lead a model to force a destructive step; the note says to ask the user when the
  step needs approval, and the permission policy still applies. No real-model test.
