# Round 59: `result_tables`

## What it does

When `result_shaping` handles a catalog or MCP tool's JSON result, each list of 3 or more records is written as a table: one header line with the keys, one row per record, instead of repeating every key in every record.

```
{"has_more": true, "data": "[table below]"}
data[25]{id,amount,currency,status,billing_details.name,billing_details.email,description}:
ch_3f1a9c0e2b7d,4200,usd,succeeded,Ana Ruiz,user17@example.com,Subscription renewal
...
```

Cells are numbers, true/false/null as in JSON; plain strings bare; strings that hold a comma or quote, start with a bracket, have edge spaces, or would read as a number or keyword in JSON quotes; lists and objects as compact JSON. An empty cell means the record has no such key. Fields whose every value is an object are flattened one level (`billing_details.name`). The table is used only when it saves at least 10% of tokens (`result_tables.min_saving`), the list has at least 3 records (`result_tables.min_rows`), and at least half the cells hold a value; otherwise the result stays JSON. The existing "N more list items not shown" note is kept.

Nothing is lost: `tables.untabulate` turns the text back into the same JSON value, and the tests check that on edge values and on every bench payload.

Code: `harness/tools/tables.py`, called from `harness/tools/shaping.py`. Flag `result_tables`, on by default; stat `table_results`.

## Why

The log's TOON/TRON study (Know Center Graz) found compact notation for tool schemas and results cut input tokens 18 to 27%, with some models reading compact input better, while compressing the model's own calls hurt. This applies the idea only to what the model reads, never to what it writes.

## Evidence

Bench: `python3 -m harness.tools.bench.tables`. Ten payload shapes modeled on public API responses (GitHub issues, Stripe-style charges, Jira search, Slack history, calendar events, file listings, log search, product search, a sparse list, a two-item list), cut to 25 items as shaping does. Two token counters: the harness's chars/4, and a proxy that counts each word and each symbol as a token, closer to how BPE tokenizers split JSON.

| Shape | Saved vs today's JSON (chars/4) | vs minified JSON | Saved (word+symbol proxy) |
|---|---|---|---|
| GitHub issues | 29.3% | 24.5% | 38.5% |
| Charges | 55.7% | 50.4% | 67.0% |
| Jira search | 38.7% | 33.8% | 41.2% |
| Slack history | 25.6% | 21.3% | 45.8% |
| Calendar events | 33.0% | 28.1% | 37.1% |
| File listing | 45.8% | 37.7% | 53.8% |
| Log search | 38.1% | 34.6% | 53.9% |
| Product search | 52.8% | 47.8% | 58.5% |
| Sparse records | not applied | | |
| Two items | not applied | | |
| All | 36.4% | 31.2% | 44.9% |

Seed 1: 36.1% / 30.8% / 44.3%. All applied payloads round-trip exactly. The "vs minified" column shows what the table buys beyond just dropping spaces.

What this does not show: whether a model reads the table as accurately as the JSON. The source study saw mixed effects by model, so this needs a real-model check (answer questions over the same payload in both forms) before it is trusted as a default. That run needs an API key and Pranjal's yes. If the lead prefers to wait, `result_tables` can go in RECOMMENDED_OFF.

Ablation (`full` vs `-result_tables`, 4 families, 2 profiles, 3 seeds): identical, 23/24, cost 0.6838, 229 steps; the scripted families never produce a shaped JSON result, so the flag never fires there.

Tests: `tests/test_tools_tables.py` (7). Full suite 643 OK, efficiency check clean.
