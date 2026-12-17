# Tools round 26: grep on untidy repositories

Switch: `grep_guard` (default on). File: `harness/tools/fs.py`. Related research-log ideas:
SWE-agent's summarized search (cap at 50, tell the model how to narrow) and the round 24 finding
that very long lines hide content.

## Problems
- A hit in a minified file showed the first 200 characters of the line, which usually do not
  contain the match.
- Past `max_results` (50) the tool said only "N more matches not shown", so a file whose single
  hit came late in sort order was invisible.
- Binary files were searched as text, adding replacement characters to the result.

## Change
Hits show a 200-character window centred on the match (with "..." where cut). Binary files (a
NUL byte in the first 8 KB) are searched as bytes and only named: "[binary files that match, not
shown: logo.png]". Past the cap, the result lists the remaining files with their hit counts (up
to 20, most hits first) and suggests `path=`. A tidy repository gives byte-identical output.

## Eval (`python -m harness.tools.bench.grep_quality`, through the agent's tool path)

| measure | grep_guard off | grep_guard on |
|---|---|---|
| file past the cap named (TODO) | no | yes |
| TODO result tokens | 466 | 519 |
| match visible in minified hit | no | yes |
| replacement chars from binary | 12 | 0 |
| binary match reported by name | yes | yes |
| API_KEY_HEADER result tokens | 80 | 80 |

The overflow list costs about 50 tokens when the cap is hit and nothing otherwise. Full suite:
260 tests, only the two known `test_recommended` failures for `apply_patch_tool`; efficiency
check clean.

Tests: `tests/test_tools_grep_guard.py` (5).
