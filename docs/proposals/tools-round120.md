# Tools round 120: notice when an outside tool's results change shape

From the ideas log: ToolBench-X (arXiv 2606.25819) lists output drift among five recoverable tool faults; naming
the fault raised recovery 25.5 to 35.5 points over 5 models where 10 extra turns gave 3.5 to 11.5, and 48.6% of
failures were the model carrying on as if nothing had changed. Schema pins (round 86) catch a changed tool schema;
a service can also change what it returns without touching the schema (price becomes price_cents, "12.50" becomes
1250, a field disappears), and nothing errors.

## What it does (harness/tools/shapedrift.py, new flag result_shape_drift, default on)
Wraps outside tools (MCP, catalog). Per tool and set of argument names, it keeps the shape of its JSON results:
top-level keys and the keys of records in top-level lists, each with its value type (null ignored), for the run and
in .harness/result-shapes.json across runs. A new result is compared with the stored shape:
- a key present in every record of every earlier result (at least two records) is missing from all records now;
- a key whose values were always one type now always have another.
Then one note: what is gone, what is new beside it (a likely rename), what changed type, and to check units and
meaning before using or comparing values. The stored shape is then replaced, so the note comes once per change.
Skipped: errors, empty or non-JSON results, calls whose arguments choose fields (fields, select, include, expand,
projection, view, format...), and records of a kind not seen before (a type/kind/object field with a new value).
Optional keys, nulls, empty lists, added keys and mixed record kinds never fire. Stat result_shape_drift.

## Evals (harness/tools/bench/shape_drift.py)
Sequences of results from one tool; drift sequences change at a known call, benign ones only vary.

| set | drift caught | notes at other calls | benign sequences with a note |
|---|---|---|---|
| dev | 5/5 | 0 | 0/8 |
| held-out, written before the first run, run once | 5/5 | 0 | 0/6 |

Drift: rename with unit change, text to number, field dropped, top-level key renamed, change across two runs; held
out: date text to epoch number, status text to object, user renamed owner, tags list to comma text, email dropped
across runs. Benign: optional fields, nulls, empty lists, int vs float, field added, a projection call, an error
result; held out: keys in half the records, lists sometimes empty, null then text, an event feed of mixed kinds, list
vs get-by-id calls, a smaller last page. One benign case (a search that returns another kind of record) was added
after the held-out run, with the record-kind rule that handles it.
Flag off: 0 notes. No simulated agent arm this round: what a model does with the note is not measured.

## Checks
Suite OK (1,115 tests, 1 skipped). Efficiency: no regressions. 18-family ablation full vs -result_shape_drift
identical (138/162, 25.273, 3613 steps) with 0 notes over all 324 episodes, so no false alarms on the families'
catalog and MCP tools. tools_catalog 6 seeds identical.

## Limits
- Only JSON results; drift inside text results is not seen.
- Only top-level keys and keys of records in top-level lists; a change deeper in nested objects is missed.
- A unit change that keeps the name and type (dollars to cents, both numbers) is invisible to this check.
- A tool whose result shape depends on argument values (not names) can still raise a false note; the record-kind
  rule covers the common search-of-several-kinds case only.
