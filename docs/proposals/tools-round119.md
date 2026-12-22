# Tools round 119: explain an empty result when a filter value is spelled unlike the data

From the ideas log: SilentProbe (arXiv 2609.00035) found 88 of 88 scored attempts failed when a parameter's
allowed values were shown only by example, with agent loops detecting 12% and repairing none; Datadog's agent
experience work (Dec 2026) made empty results say what to widen. Many services match filter values exactly, answer
"In Progress" against in_progress with an empty list and no error, and the model reports that nothing exists.
Round 114 covers values a tool description lists; this round covers values the data itself has shown.

## What it does (harness/tools/valuehints.py, new flag empty_result_value_hints, default on)
Wraps outside read-only tools (MCP servers, catalog tools). For each service it keeps the short string values its
results returned, by field name (no spaces up to 64 characters, or up to three words in 24 characters, 200 per
field). When a read comes back empty (empty list, the one list field empty, count/total 0, or a short "no results"
/ "not found" text), each string argument is compared with the values seen for the field of the same name (also
with _filter, _eq, _in, filter_, by_ removed):
- a value equal to a seen one after lower-casing and ignoring spaces, dashes, underscores, dots and a final "s":
  the note names the spelling the data uses and says to try it before concluding there is nothing;
- otherwise, when the field has shown at most 10 values and the sent one is not among them: the note lists them as
  the values seen so far, saying others may exist.
The note goes into the tool's own result, inside its untrusted-data fence, since it quotes service values. It
wraps the tool function rather than using after_tool, because later shaping (tables, trimming of empty fields)
changes the result first. Stat empty_result_value_hints; state survives a resume.

## Evals (harness/tools/bench/value_hints.py)
Simulated exact-match services; each task makes an unfiltered call, then a filtered one. Simulated agent answers
"none" on an empty result unless the note names a spelling, then retries once with it.

| set | tasks | wrong answers off -> on | spelling hints on results right to be empty | value lists on them |
|---|---|---|---|---|
| dev (orders: status, region) | 7 | 4 -> 0 | 0 | 2 |
| held-out, written before the first run, run once (tickets: state, team, type) | 8 | 4 -> 0 | 0 | 3 |

The 4 near misses in each set ("In Progress", "on-hold", "Shipped", "US East"; "open", "data-eng",
"waiting_for_customer", "bugs") all became right answers. Value lists appeared on every truly empty result, as
designed; they are information, not a change of answer, and the simulated agent does not act on them.

## Checks
Suite OK on rerun (first run: the known timing-sensitive MCP slow-server test). Efficiency: no regressions.
18-family ablation full vs -empty_result_value_hints identical (138/162, 25.273, 3613 steps, 0 hints); tools_catalog
6 seeds identical.

## Limits
- Only values already seen from the same service help; the first filtered call into an unseen field gets nothing.
- The "final s" rule can join two real values (item / items); a spelling hint then points at the other one.
- The simulated agent trusts the hint; whether a real model retries rather than reporting "none" is not measured.
- Value lists add text to empty results that were right; on a service with many empty answers that is noise.
