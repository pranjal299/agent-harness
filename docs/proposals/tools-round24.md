# Tools round 24: read_file handles binary files and very long lines

Switch: `read_file_guard` (default on). File: `harness/tools/fs.py`.

## Problem (found while building the eval)
A minified bundle is one huge line. read_file returns the header line plus that line; the core
output cap (2000 tokens) then cuts its head back to the last newline, which is the end of the
header. The model gets this and nothing else:

    [bundle.min.js lines 1-1 of 1]
    [output truncated: 60009 tokens total, showing the first 2000. Full output saved to
    .harness/spill/read_file_1.txt; grep it or read_file it with offset/limit.]

"Showing the first 2000" shows none, and reading the spill file the same way gives the same
result, so the model can loop. A JSON file with a few 6,000-character lines loses everything
after them in the window. A binary file comes back as about 1,000 tokens of replacement
characters.

## Change
With the switch on, read_file reports a binary file (a NUL byte in the first 8 KB) by type and
size with a pointer to `file`/`xxd`, and cuts any line longer than 2000 characters, saying how
many characters were left out and giving the exact `sed -n 'Np' FILE | cut -c2001-4000`
command to see more. Ordinary files come back byte for byte as before, and the read still
counts for the edit staleness check.

## Eval (`python -m harness.tools.bench.read_guard`, through the agent's own tool path)

| file | tokens (off / on) | needed text visible (off / on) | replacement chars (off / on) |
|---|---|---|---|
| app.py (ordinary source) | 338 / 338 | yes / yes | 0 / 0 |
| bundle.min.js (one 240k-char line) | 61 / 549 | no / yes | 0 / 0 |
| data.json (3 lines of 6,000 chars mid-window) | 1732 / 1940 | no / yes | 0 / 0 |
| logo.png (40 KB binary) | 1025 / 52 | no / yes (type reported) | 1478 / 0 |

app.py output is identical with the switch on and off. Full suite: 245 tests, only the two
known `test_recommended` failures for `apply_patch_tool`.

## Core change proposed for the lead
`Agent._postprocess` cuts the capped head back to its last newline. When the head holds one
long line, that drops the whole line, for any content tool (`bash` output with a short first
line and a long second one hits it too). Proposal: cut at the last newline only if that keeps at
least half of the head; otherwise keep the head as is. read_file no longer depends on this, but
other tools do.

Tests: `tests/test_tools_read_guard.py` (7).
