# Tools round 27: clean bash output before the model reads it

Flag: `bash_output_clean` (on by default). Code: `harness/tools/shell.py` (`clean_output`).

## Problem
Commands such as pip, npm, pytest with colour, and download tools write terminal control output: ANSI colour
codes, progress bars redrawn with `\r`, and the same warning line printed hundreds of times. The model pays
tokens for all of it, and the line that matters (the final progress state, a "FAILED" wrapped in colour
codes) is often hidden in the noise or cut off by the output cap.

## Change
`clean_output` runs on every bash result and on timeout tails:
- strips ANSI CSI and OSC sequences;
- resolves `\r` redraws to what a terminal would show last;
- folds 3 or more identical non-blank lines into one line plus `[previous line repeated N more times]`.
Plain output passes through unchanged.

## Eval: `python3 -m harness.tools.bench.bash_clean`
| script | tokens off | tokens on | key line readable off / on |
|---|---|---|---|
| progress bar (200 redraws) | 2051 | 36 | no / yes |
| coloured test output | 389 | 319 | no / yes |
| 200 repeated warnings | 2040 | 39 | yes / yes |
| plain output | 20 | 20 | identical |

Full suite: 266 tests, only the 2 known test_recommended failures (apply_patch_tool, waiting on the lead).
Efficiency check: no regressions.

## Note for the lead
No core change needed. If core grows other tools that run subprocesses, `clean_output` can be imported from
`harness.tools.shell`.
