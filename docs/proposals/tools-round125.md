# Tools round 125: result_scope_line reads page numbers and nested results

**Gap from round 123.** The scope line missed a page count two levels down (meta.pagination.total_pages), and looked
for the record list and paging fields only at the top level or one level down.

**Change** (`harness/tools/scopeline.py`, same flag):
- the record list is found up to three levels down when there is none at the top (GraphQL data.orders.edges,
  Elasticsearch hits.hits); paging fields are read anywhere outside it up to three levels, shallowest first;
- page counts (total_pages, totalPages, last_page, page_count...) with the current page (page, current_page, Spring's
  0-based number): more pages when the current page is below the count, or when there is a count above 1 and no page;
- last: false means more, last: true is an explicit end; more total names (totalElements, @odata.count,
  total_records...) and next_page_url.

**Bench** (`python3 -m harness.tools.bench.scope_line`, careful agent + line; right answers to two whole-set questions):

| set | literal | careful | careful + line |
|---|---|---|---|
| dev, 7 services | 4/14 | 12/14 | 14/14 |
| held-out 1, 7 | 4/14 | 13/14 | 13/14 |
| held-out 2, 6 (round 123's miss) | 4/12 | 7/12 | 12/12 (was 10/12) |
| held-out 3, 6 (Laravel, Spring, GraphQL edges, OData count, two complete), written before this round's code ran, run once | 4/12 | 7/12 (first run 6) | 12/12 (first run 11) |

No lines on complete results in any set; no partial result without a line. Held-out 3's first run lost one answer to a
bench bug: the records' own "total" amount field was read by the simulated agents as a record count when the JSON stayed
nested (not turned into a table). The field is now named "amount"; this changed no other set's numbers.

**Checks.** Suite 1,138 OK; efficiency clean; 18-family ablation full vs -result_scope_line identical (138/162, cost
25.273, 3,613 steps); tools_catalog identical.

**Limits.** Simulated agents; record lists deeper than three levels are not found.
