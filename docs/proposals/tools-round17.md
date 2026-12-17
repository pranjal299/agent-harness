# Tools round 17: edit_file anchors a leading blank line

**Flag:** `edit_anchor_blank_edge` (default **on**). **Files:** `harness/tools/fs.py`, `harness/tools/bench/edit_fuzz.py`, `tests/test_tools_edits.py`.

## Problem (found by round 16's bench)

`edit_file` matched `old_string` as a plain substring. When `old_string` starts with a newline
(a blank line above the code, which models copy often), that newline can match the end of any
line. If the model also dropped the line under the blank, the edit lands beside the line it meant
to replace and the file is silently wrong. Even strict mode (no fuzzy matching) did this.

## Change

With the flag on, an `old_string` starting with a newline only matches at a line boundary, so its
leading blank line has to be a real blank line. The relative-indent fuzzy fallback keeps blank
edge lines as anchors for the same reason. Mid-line substrings without a leading newline still
match as before, and `replace_all` uses the same match positions.

## Eval: `python -m harness.tools.bench.edit_fuzz` (200 spans per row)

| mistake | strict | strict + anchor | relative indent + strip numbers | all (+ anchor) |
|---|---|---|---|---|
| exact | 200/200 ok | 200/200 ok | 200/200 ok | 200/200 ok |
| trailing_ws | 0/200 | 0/200 | 200/200 ok | 200/200 ok |
| indent_off | 0/200 | 0/200 | 200/200 ok | 200/200 ok |
| tabs | 35/200 | 35/200 | 191/200 ok | 191/200 ok |
| numbers_both / numbers_old | 0/200 | 0/200 | 200/200 ok | 200/200 ok |
| dropped_line (must reject) | **20 wrong** | **11 wrong** | **22 wrong** | **11 wrong** |
| other_file (must reject) | 0 wrong | 0 wrong | 0 wrong | 0 wrong |

Wrong edits on `dropped_line` halve (22 to 11) with no loss on any other row. Of the 11 left, 4
dropped a blank line (the result only differs by a blank line) and 7 are lookalikes or spans whose
last line is blank. Anchoring a *trailing* blank line the same way would catch some of those, but
models often end `old_string` with the newline of its last line, so that would refuse legitimate
edits this bench cannot see. I left it out.

The suite passes (172 tests) and the efficiency check reports no regressions.
