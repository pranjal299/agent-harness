# Tools round 114: allowed values stated in descriptions become schema checks

From the ideas log part 4: SilentProbe (Texas A&M/Monid, arXiv 2609.00035). When a tool's allowed values exist only
in prose, a wrong value reaches the server and often fails silently: an empty result, or a default applied.
- Prose-only constraints failed silently 44 of 61 times; machine-checkable ones gave an honest error 111 of 111.
- A vocabulary shown only by example failed all 88 scored attempts; with an enum, none of 89 did.
- 15.2% of 721k public parameters had checkable constraints.
Many MCP servers write "status: one of open, closed, pending" and leave the schema a bare string.

## What it does (harness/tools/prose.py, new flag schema_from_prose, default on)
For external tools (MCP and catalog):
- a string parameter with no enum whose description states a closed list ("one of a, b, c", "allowed/valid/
  supported/possible values are ...", "must be 'x' or 'y'", "either `json` or `csv`", a|b|c) gets that list as
  its enum;
- an integer or number parameter with no bounds whose description says "between 1 and 100", "at most 50",
  "up to 200" or "at least 0" gets minimum/maximum.
strict_schema then refuses a value outside them before the call, with a did-you-mean or the allowed list.
Conservative on purpose, since a wrong enum refuses valid values:
- lists given as examples ("e.g.", "such as", "like", "for example", "...", "and so on") are never used;
- a parenthesised list ("Priority (low, medium, high)") is not used;
- items must be short single tokens, so "either a user id or an email address" is not a list.
Derived checks are marked "x-from-description": true. Stat schema_from_prose.

## Evals (harness/tools/bench/prose_constraints.py)
- Extraction: 21 labeled descriptions, 21 exact, 0 wrong derivations, 0 misses; held-out 6, written after the
  extractor, 6 exact, 0 wrong. Both sets are mine and written knowing the rules; the main set overlaps the nine
  I checked while building. The catalog task's 297 parameters: 0 derived (none states a list in prose).
- Silent failures: a ticket tool whose server returns an empty list for an unknown status. Before: 5 of 5 near-
  miss values ("Closed", "in-progress", "resolved", "OPEN", "pendng") came back as a silent empty result. Round
  114: 0 of 5; all 5 got an honest error before the call (2 with a did-you-mean, the rest with the list), and 0 of
  3 right values were refused.

Suite OK (1 skipped), efficiency clean. 18-family ablation and tools_catalog (6 seeds x 3) identical
(138/162, 25.273, 3613 steps; 0 derivations, so no family exercises it).

## Limits
- A description whose list is incomplete makes a right value fail with a clear error instead of passing.
  Tradeoff: an honest error the model can report, against a silent wrong result.
- English phrasing only; lists split across sentences are not read.
