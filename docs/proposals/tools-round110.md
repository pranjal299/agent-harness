# Tools round 110: fit over-cap JSON results by structure

From the ideas log part 3: delivery-aware tool-result logging (arXiv 2610.36114, via a DEV post). A fixed-length
cut of JSON tool results broke about a third of them at under 6% window use, and one list was delivered 4.7% vs
99.3% for another, because a position cut drops whatever comes later. Accuracy split the same way; the fix the
study names is cutting by structure, not position.

## What it does (harness/tools/shaping.py, new flag result_fit_structure, default on)
When a catalog/MCP result is JSON and still over the output cap after the usual shaping (empty fields dropped,
lists trimmed to 25), it is fitted by structure instead of being cut at a character count:
- every list is cut the same way (first k items, or the salient picker's choice when result_keep_salient is on),
  with k found by binary search;
- long strings are shortened (2000, 500, 200, then 80 characters, each ending with how much was left out);
- the fit keeps the most items per list and, among fits with as many, the longest strings;
- the result stays whole JSON (or a whole table with result_tables), every field is present, and shape's own
  note says how many items were left out; a line says when long text was shortened.
If the result is not JSON, or cannot fit even at one item per list with 80-character strings (for example
thousands of plain keys), the old position cut applies. The response_format="concise" tip is kept. Stat
fit_structure.

## Evals (harness/tools/bench/structural_fit.py)
Each case is one catalog tool returning a large JSON result and names the value a task needs from it.
result_tables off, so "parses" can be checked directly.

| set | arm | still valid JSON | needed value delivered | top-level fields delivered |
|---|---|---|---|---|
| main (6) | position cut (before) | 0/6 | 0/6 | 6/11 |
| main (6) | structure fit | 6/6 | 6/6 | 11/11 |
| held-out (4) | position cut | 0/4 | 0/4 | 3/6 |
| held-out (4) | structure fit | 4/4 | 3/4 | 6/6 |

With result_tables on (main): needed values 1/6 to 6/6 (3 of the fitted results are tables, by design).
The held-out miss is a value at position 31 of a top-level list, past the usual 25-item trim, so no arm shows it.
One change after a first run: the first version kept full strings and fewer records, which missed the last
record of 12 tickets with long bodies (main 5/6); it now shortens strings before giving up items. The held-out
set ran once before that change (3/4, same miss) and once after (3/4).

Suite 1064 OK (1 skipped), efficiency clean. 18-family ablation full vs -result_fit_structure identical
(138/162, 25.273, 3613 steps); tools_catalog and tools_long_output, 8 seeds x 3 profiles: identical too.
No episode family returns an over-cap JSON catalog result, so this has no end-to-end evidence yet.

## For the lead / ws/evals
A family whose answer sits after a long list in one MCP result (a paging cursor, a second list, a trailing
status) would show this in the gate. Both cut types fit the existing catalog task fixtures.
