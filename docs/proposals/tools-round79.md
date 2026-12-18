# Tools round 79: keep the records that matter when a long list is cut (`result_keep_salient`)

## Problem
`result_shaping` cuts each long JSON list in a catalog or MCP result to its first `result_shaping.max_items`
(25) items. The record the model needs (the one failed CI run among 400, the pod in CrashLoopBackOff, the order
80 times the usual size, the item named in the model's own query that the tool did not filter on) is often past
position 25. Agents almost never ask for page 2 of a cut result, so it never reaches context.

Sources (ideas log): the first-chunk study (keyword pick 35% vs 24% needed items in view; "raise the limit first,
keep ranking simple"), Headroom's JSON compressor (keeps errors, outliers and boundaries).

## What it does
`harness/tools/salient.py`, used by `shaping.trim_json` through a picker. When a list of records is cut, the
same number of items is kept:

- the first `result_keep_salient.head` items (default 40% of the budget, at least 1);
- then, up to the rest of the budget, records that stand out, ranked:
  1. words from the call's own arguments that at most 30% of the records contain;
  2. a problem: an error word in a status-like field (status, state, conclusion, level, phase, ...), a
     non-empty error/exception field, success/ok/passed = false, a non-zero exit code, an HTTP status 400-599;
  3. an unusual value, most unusual first: a robust z-score over `result_keep_salient.z` (3.5) from the median
     and MAD (for non-negative fields the smaller of the raw and log-scale scores, so heavy tails and runs of
     ids are not flagged), or a value seen once (or in at most 1% of records) in a field holding at most 12
     categories.
- budget the stand-outs do not use goes back to the head, so a uniform list is cut exactly as before.

Kept records stay in order. The note says which positions were kept and why, for example
`[375 more list items not shown (showing 25 of 400: the first 24, 1 with an error or failed status (position
134)). Narrow the query or filter, ...]`. Lists of plain values are cut at the top as before. On by default;
inert unless a list of records is actually cut.

## Evidence
`PYTHONPATH=. python3 -m harness.tools.bench.salient_records` - six kinds of listing with realistic noise
(heavy-tailed durations and sizes, several statuses in normal use), sizes 50/100/400/1000, 240 lists per row,
needle at a uniformly random position, cut to 25, tables on.

| needle | first 25 | salient | tokens first 25 | tokens salient |
|---|---|---|---|---|
| failed status or error field | 17.1% | 100% | 286 | 301 |
| number 80x the largest | 21.7% | 100% | 286 | 295 |
| number 5x the median | 19.2% | 22.1% | 286 | 289 |
| word from the call's arguments | 24.6% | 100% | 286 | 300 |
| rare status that is not an error word | 15.0% | 100% | 286 | 296 |
| ordinary record, nothing marks it | 19.6% | 19.2% | 286 | 289 |

By list size (marked needles): first 25 finds 50.8% at n=50 and 1.2% at n=1000; salient 100% at every size.

With no needle, 0.65 records per list are picked only because they look unusual (0.15 to 0.33 in five domains,
2.53 for issue lists, where comment counts have a long tail). Those take head slots, which is why an ordinary
record is in view 19.2% vs 19.6% of the time. z sweep: 3.0 gives 1.23 false picks per list, 3.5 gives 0.62,
4.5 gives 0.40; the 80x outlier is found at all of them, the 5x one at none.

The bench is built so that marked needles are findable; the 100% rows say the rules work on the cases they are
written for, not that real needles are always marked. The honest gains are the gap between the two columns on
marked records and the near-zero cost on unmarked ones.

Ablation, 6 families x mid/strong x 3 seeds: full vs -result_keep_salient identical (35/36, cost 4.673, 703
steps); no eval family cuts a list of records. Suite 865 OK; efficiency check clean.

## Limits
- The sim never asks about a record in a long list, so there is no downstream success number; a real-model run
  over listing tools (GitHub runs, kubectl, logs) would settle it.
- Mild outliers (5x the median in a heavy-tailed field) are not caught, by design: catching them would flag
  the field's normal tail.
- When more records stand out than the budget holds, the earliest problems win; the note says how many
  positions were kept but not how many more problems were left out.
- Only applies where result_shaping applies (direct calls to catalog and MCP tools). Spilled outputs keep their
  head; json_sql is the way into the rest.

## Options
`result_keep_salient.head` (int), `result_keep_salient.z` (float). Off: `-result_keep_salient`.
