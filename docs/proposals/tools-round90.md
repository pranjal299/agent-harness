# Tools round 90: search_tools finds a tool named in another spelling

**Under the existing flag** `tool_search_bm25`. **Files:** harness/tools/search.py (BM25Index),
harness/tools/bench/search_names.py, tests/test_tools_search_names.py.

The ideas log's PayPal tool gateway resolved exact tool names before search (Hit@1 36% to 74%; 64% of
production calls named a tool). Our BM25 ranker already boosted a query that contains the tool's name
verbatim, but not `billing-create-invoice`, `billingCreateInvoice`, `BILLING CREATE INVOICE` or
`billing.create_invoice`. The boost now compares names after the normalization from round 85 (case,
camelCase, dashes, dots, spaces), and gives a smaller boost when the query is the tool's name without its
namespace (two words or more, so one word like "invoice" is not treated as a name).

Recall@1 on the 150-tool catalog, 60 targets per seed (seed 0 seen while writing; seed 1 not):

| query form | seed 0 before | seed 0 after | seed 1 before | seed 1 after |
|---|---|---|---|---|
| exact name | 60/60 | 60/60 | 60/60 | 60/60 |
| dashes / camelCase / upper+spaces / dotted | 48/60 each | 60/60 each | 49/60 each | 60/60 each |
| name inside a sentence | 60/60 | 60/60 | 60/60 | 60/60 |
| name without namespace (unique ones) | 8/8 | 8/8 | 10/10 | 10/10 |

Over all 23 catalog tools whose short name is unique: 21/23 to 23/23. A short name shared by several
namespaces (`get_item` exists in 20) stays ambiguous, as it should.

The natural-language query sets of the existing search_recall bench give identical numbers before and
after. Suite 956 OK; efficiency check clean; 18 families with the full config 138/162, cost 25.273,
3613 steps (unchanged).
