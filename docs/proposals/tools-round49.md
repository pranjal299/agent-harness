# Tools round 49: acronym matching in focused reads (`read_focus`)

## What changed
`harness/tools/focus.py` ranks file sections against the model's focus question. It now also matches
acronyms both ways (toggle `ACRONYMS` in focus.py; on by default, inside the existing `read_focus` flag):

- A query phrase like "server sent events" also looks for `sse`, and a short query word like "TTL"
  matches sections whose word runs have those initials ("time to live").
- A section whose heading line holds a query acronym gets the same head bonus as one holding a query word,
  so a definition (`def _read_sse`) outranks its callers.

## Evidence
`python3 -m harness.tools.bench.read_focus`

| Set | Acronyms off | Acronyms on | Tokens per question |
|---|---|---|---|
| Main set (18 questions) | 17/18 | 18/18 (SSE question now found) | 1581 |
| Held-out set (10 questions over redact.py, mcp_config.py, shell.py, mcp.py) | 10/10 | 10/10 | — |

The held-out set was written after the change to check for overfitting: no regression, no gain there.
Ablation (bugfix, safety, stale, longread; mid and strong; 3 seeds): full 24/24, cost 3.1934, 429 steps;
`-read_focus` 24/24, 3.1881, 429. The sim families don't ask acronym questions, so this is neutral there.
Suite: 529 tests OK; efficiency check clean.

## Dropped this round: table encoding (TOON) for uniform lists
I looked at encoding uniform tool-result lists as compact tables. The TOON evaluation (arXiv 2605.29676)
found only 2 to 18% token savings in tool loops, at roughly a 9 percentage-point accuracy cost. Our JSON
results already go through `result_fields` projection, so I'm not building it.

## For the lead
Nothing to change in core. The acronym step is cheap (initials of 3–4 word runs per section).
