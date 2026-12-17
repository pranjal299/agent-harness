# Tools round 11: edit_file leniency (line-number prefixes, relative indentation)

Idea from the research log: Aider's lenient patch apply (a 9x rise in edit errors without it).
The harness already had `fuzzy_edit` (whitespace-tolerant match plus re-indent). This round
measures it on real code and adds two switches, both on by default:

- `edit_strip_line_numbers` (harness/tools/edits.py, middleware): when old_string is not in the
  file verbatim and every non-blank line starts with read_file's `NN| ` prefix, strip the
  prefixes from old_string (and from new_string if it has them too). Counted as
  `edit_prefix_strips`.
- `fuzzy_edit_relative_indent` (harness/tools/fs.py): fuzzy edits now compare indentation in
  columns (tabs = 4), require the match to have the same relative indentation as old_string,
  and move every line of new_string by the same amount. Off restores the old re-indent.

## The bench: harness/tools/bench/edit_fuzz.py

200 unique 1–6 line spans of this repo's own Python, each edited through the real agent and
edit_file (read_file first, so the stale check passes), with the copy mistakes models make.
"wrong" means the file changed but not as intended; everything else not "ok" was refused and
left the file unchanged.

| mistake | strict | fuzzy (main) | fuzzy, relative indent | relative indent + strip numbers |
|---|---|---|---|---|
| exact | 200/200 ok, 0 wrong | 200/200 ok, 0 wrong | 200/200 ok, 0 wrong | 200/200 ok, 0 wrong |
| trailing_ws | 0/200 ok, 0 wrong | 200/200 ok, 0 wrong | 200/200 ok, 0 wrong | 200/200 ok, 0 wrong |
| indent_off | 0/200 ok, 0 wrong | 152/200 ok, 12 wrong | 200/200 ok, 0 wrong | 200/200 ok, 0 wrong |
| tabs | 41/200 ok, 0 wrong | 85/200 ok, 38 wrong | 193/200 ok, 0 wrong | 193/200 ok, 0 wrong |
| numbers_both | 0/200 ok, 0 wrong | 0/200 ok, 0 wrong | 0/200 ok, 0 wrong | 200/200 ok, 0 wrong |
| numbers_old | 0/200 ok, 0 wrong | 0/200 ok, 0 wrong | 0/200 ok, 0 wrong | 200/200 ok, 0 wrong |
| dropped_line (must reject) | 0/141 ok, 12 wrong | 0/141 ok, 13 wrong | 0/141 ok, 13 wrong | 0/141 ok, 13 wrong |
| other_file (must reject) | 0/190 ok, 0 wrong | 0/190 ok, 0 wrong | 0/190 ok, 0 wrong | 0/190 ok, 0 wrong |

## What it shows

- **A bug in the existing fuzzy edit.** When old_string's indentation was off, the old
  re-indent moved only lines indented at least as deep as the first line. Lines less indented
  kept the model's indentation, so 12 of 200 indent mistakes and 38 of 200 tab mistakes were
  written to disk with Python blocks shifted, and no error came back. The relative-indent
  version gets 200/200 and 193/200 right with 0 wrong; the 7 left are spans where the tab
  swap also changed text inside strings, which it rightly refuses.
- **Line-number prefixes** were refused by every earlier config (400 of 400). Stripping them
  lands all 400 with 0 wrong. A file that really contains "3| " text is untouched, because the
  middleware acts only when the verbatim match fails (test_verbatim_match_left_alone).
- **dropped_line** (12–13 wrong in every config, strict included): with a middle line dropped,
  the shorter old_string still occurred verbatim elsewhere in the file, so the edit did exactly
  what was asked. No edit tool can catch that; it is not a leniency cost.

## Agent evals

bugfix, bugfix_hard and stale, 20 seeds x 3 profiles, full vs both switches off: identical
except one bugfix_hard weak episode (18 vs 17 out of 20), which is in line with the loop-detector
timing noise from round 7. The simulated model copies old_string exactly, so these families
cannot show the gain; the bench above is the evidence. Efficiency check passes.

## For ws/evals and the lead

- Suggest a SimModel "sloppy copy" option that sometimes adds read_file prefixes or shifts
  indentation in old_string, so families can measure edit leniency end to end.
- fs.py is in my package, but `fuzzy_edit` is a core flag: the lead may want to make
  `fuzzy_edit_relative_indent` the only behaviour once merged, since the old one writes wrong
  edits silently.
