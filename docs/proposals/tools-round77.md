# Tools round 77: line-number density in read_file as a per-model setting (`read_line_numbers`)

## The problem
read_file numbers every line it shows ("  12| code"). Those prefixes are paid for on every read. Whether they
earn their cost depends on the model: Factory measured numbering every line at -22% cost for Opus on one task
but +8% for GLM and +32% for Kimi, and made it opt-in per model; Cursor A/B-tested numbering only every tenth
line and saw -1.6% cache-read tokens with no quality loss (ideas log, Dec 17). This harness had one fixed format.

## What it does
Flag `read_line_numbers` (tools, on by default; changes nothing unless configured). harness/tools/linenums.py:
- `cfg.extra["read_line_numbers"]` is "every" (today's format), "tenth" (the window's first line and every line
  whose number ends in 0) or "none" (no prefixes), or a dict from model-name glob to one of those, with the
  longest matching glob winning and "*" as the fallback. `read_line_numbers.mode` also takes one mode, so an eval
  config can say `full|read_line_numbers.mode=tenth`. Bad values raise.
- The window header still gives the first and last line numbers and says which density is in use, so offset
  paging and the "N more lines" note work in every mode.
- Sparse numbering makes a new edit mistake possible: a block pasted from the read where one line carries "20| "
  and the rest do not. edit_strip_line_numbers only fires when every line is prefixed, so it skips these. Under
  this flag, when old_string is not in the file, some but not all of its lines carry a prefix, and the stripped
  text occurs in the file exactly once, edit_file gets the stripped text (new_string loses the same prefixes).
  If the stripped text occurs twice, or the prefix really is in the file, nothing changes.
- Stat: edit_sparse_prefix_strips.

## Evidence
- Bench `python -m harness.tools.bench.line_numbers`, part 1: every 100-line window over this repo's 80 harness
  Python files (15,610 lines). "BPE proxy" counts each run of up to 3 digits, word, punctuation mark and
  whitespace run as one token; real tokenizers differ, so it is a range check.

  | density | chars | chars/4 estimate | BPE proxy | vs every (estimate) | vs every (proxy) |
  |---|---|---|---|---|---|
  | every | 815,171 | 203,869 | 324,631 | 0 | 0 |
  | tenth | 746,840 | 186,784 | 282,976 | -8.4% | -12.8% |
  | none | 738,360 | 184,669 | 277,844 | -9.4% | -14.4% |

  Numbering every tenth line keeps about 90% of the saving of no numbers while leaving an anchor in every
  ten lines.
- Part 2: 300 edits whose old_string is a 2 to 8 line block pasted straight from the read, prefixes and all
  (new_string written clean). Edits that land with no prefix left in the file:

  | density | leniency | edits that land |
  |---|---|---|
  | every | full | 300/300 |
  | every | without edit_strip_line_numbers | 0/300 |
  | tenth | full | 300/300 |
  | tenth | without the sparse-prefix strip | 167/300 |
  | none | full | 300/300 |

  Without the new strip, sparse numbering would break 133 of 300 pasted edits (every block that contains a
  numbered line); with it, none.
- Ablation, all 18 families x weak/mid/strong x 3 seeds: full 138/162 solved, cost 25.272; tenth 138/162,
  25.085 (-0.7%); none 137/162, 24.911 (-1.4%). The cost drop is largest where the agent reads code (bugfix_hard
  -2.9% / -3.8%, planfan -2.6% / -3.3%). One weak-model benchreport episode failed with no numbers; ten seeds
  of benchreport, benchreport_bp, bugfix_hard and longread on weak and mid gave 8/20 vs 8/20 vs 7/20 on
  benchreport and identical counts on the other three, which is within noise. 6-family check: 35/36 in all three
  arms, cost 4.673 / 4.637 / 4.601.
- What this cannot show: the simulated models never use a line number to reason (cite a line, compute an
  offset, match a traceback), which is where fewer numbers could cost a real model accuracy. Factory's numbers
  say that cost is model-specific, which is why the setting is per model and the default stays "every".
- Tests: tests/test_tools_linenums.py, 9 tests. Suite 843 OK; efficiency check clean.

## For the lead
No core change and no default change. A preset could set {"*": "every"} explicitly and add globs for models
whose real-model evals show numbers don't help (Factory found GLM and Kimi among them); "tenth" is the sparse
setting I'd try first, since it keeps an anchor every ten lines for most of the saving. read_focus's excerpts
stay numbered on every line.
