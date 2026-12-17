# Tool layer, round 1: results and recommended defaults

Branch `ws/tools`. Everything here is behind a switch; this note says which switches should be on
and why. All runs use the simulated models (weak, mid, strong) with fixed workspace paths
(see `tools-eval-determinism.md`), so configs are compared on the same episodes.

## Recommended defaults

| switch | default | evidence |
|---|---|---|
| `strict_schema` | on | catches every one of 67 seeded argument mistakes (core lets 37 through silently), no false rejections, no harm on bugfix |
| `tool_search_namespaces` | on | +8 to 20 points recall on unseen phrasings; on tools_catalog never loses, wins 3 paired episodes |
| `tool_search_bm25` | on | same recall as word overlap on unseen phrasings, but loads fewer tools; with namespaces on it cuts catalog cost about 30% |
| `tool_search_direct` | off | no success gain, about 30% more cost because appending tools breaks the prompt cache |

Merge needs: `harness/tools/__init__.py` imports `search` and `strict`; `meta.py` search_tools
changes; no edits outside `harness/tools/`, `tests/`, `docs/proposals/`.

## 1. strict_schema: check arguments against the tool's schema before running it

Bench: `python -m harness.tools.bench.arg_fuzz` injects common argument mistakes into 17 schemas
(the harness's own tools plus a business catalog). "Fixed" means the call runs as intended after
coercion; "actionable" means the model gets an error that names the problem and the fix; "silent"
means the tool runs with wrong or ignored input and nobody is told.

17 schemas, 19 valid examples; false rejections: core 0, strict 0

| mistake | n | core: fixed / actionable / bare / silent | strict: fixed / actionable / bare / silent |
|---|---|---|---|
| array sent as JSON string | 3 | 0 / 3 / 0 / 0 | 3 / 0 / 0 / 0 |
| boolean as string | 1 | 1 / 0 / 0 / 0 | 1 / 0 / 0 / 0 |
| extra unknown arg | 17 | 0 / 0 / 0 / 17 | 17 / 0 / 0 / 0 |
| missing nested field | 4 | 0 / 0 / 0 / 4 | 0 / 4 / 0 / 0 |
| missing required arg | 23 | 0 / 23 / 0 / 0 | 0 / 23 / 0 / 0 |
| misspelled optional arg | 9 | 0 / 0 / 0 / 9 | 0 / 9 / 0 / 0 |
| near-miss enum value | 3 | 0 / 0 / 0 / 3 | 0 / 3 / 0 / 0 |
| number as string | 3 | 3 / 0 / 0 / 0 | 3 / 0 / 0 / 0 |
| out of range number | 3 | 0 / 0 / 0 / 3 | 0 / 3 / 0 / 0 |
| wrong nested type | 1 | 0 / 0 / 0 / 1 | 0 / 1 / 0 / 0 |
| **all** | 67 | 4 / 26 / 0 / 37 | 24 / 43 / 0 / 0 |

Unknown argument names with no close match are dropped and the tool result carries a one-line
note (`strict_schema.unknown = "drop_with_note"`); close matches ("pagse") are rejected with
"did you mean 'pages'". Set `strict_schema.unknown = "reject"` to reject both.

End-to-end check on bugfix (30 seeds, paired). The simulated model does not make these argument
mistakes, so this only shows strict checking does no harm:

| family | profile | config | success | 95% CI | mean cost $ | mean steps | mean input tok | cache read | tool errors |
|---|---|---|---|---|---|---|---|---|---|
| bugfix | weak | full | 21/30 | 0.52-0.83 | 0.0697 | 21.0 | 88,387 | 0.92 | 4.1 |
| bugfix | weak | full-strict_schema | 20/30 | 0.49-0.81 | 0.0712 | 21.4 | 91,086 | 0.92 | 4.2 |
| bugfix | mid | full | 26/30 | 0.70-0.95 | 0.0534 | 16.1 | 60,153 | 0.90 | 1.5 |
| bugfix | mid | full-strict_schema | 25/30 | 0.66-0.93 | 0.0553 | 16.6 | 63,309 | 0.90 | 1.5 |
| bugfix | strong | full | 25/30 | 0.66-0.93 | 0.0521 | 15.1 | 59,312 | 0.89 | 0.5 |
| bugfix | strong | full-strict_schema | 25/30 | 0.66-0.93 | 0.0522 | 15.1 | 59,503 | 0.89 | 0.5 |

paired full-strict_schema vs full (weak): full-strict_schema wins 3, loses 4
paired full-strict_schema vs full (mid): full-strict_schema wins 2, loses 3
paired full-strict_schema vs full (strong): full-strict_schema wins 0, loses 0

## 2. Tool search on a 150-tool catalog

Task `tools_catalog` (`harness/tools/bench/catalog_task.py`): 150 deferred tools in 25
namespaces with lookalikes (find_lead, create_quote, send_reminder); the job is find customer,
create invoice, send invoice.

### Retrieval alone (`python -m harness.tools.bench.search_recall`)

Three query sets: `in_vocab` are the phrasings the catalog task uses; `held_out` were written
afterwards; `frozen` were written after looking at held_out failures and before any further
ranker change. The synonym table was written before any of them, but in_vocab shares its words.

| ranker | query set | n | recall@1 | recall@5 | loaded with namespaces (avg tools) |
|---|---|---|---|---|---|
| word overlap (core) | in_vocab | 12 | 0.50 | 0.75 | 0.75 (16) |
| word overlap (core) | held_out | 24 | 0.50 | 0.79 | 0.88 (13) |
| word overlap (core) | frozen | 24 | 0.42 | 0.62 | 0.67 (12) |
| BM25, no synonyms | in_vocab | 12 | 0.42 | 0.75 | 0.83 (8) |
| BM25, no synonyms | held_out | 24 | 0.42 | 0.67 | 0.88 (8) |
| BM25, no synonyms | frozen | 24 | 0.33 | 0.54 | 0.67 (8) |
| BM25 + synonyms | in_vocab | 12 | 0.83 | 0.92 | 0.92 (10) |
| BM25 + synonyms | held_out | 24 | 0.46 | 0.67 | 0.88 (9) |
| BM25 + synonyms | frozen | 24 | 0.46 | 0.67 | 0.75 (9) |
| RRF(overlap, BM25+syn) | in_vocab | 12 | 0.58 | 1.00 | 1.00 (13) |
| RRF(overlap, BM25+syn) | held_out | 24 | 0.42 | 0.71 | 0.92 (12) |
| RRF(overlap, BM25+syn) | frozen | 24 | 0.42 | 0.67 | 0.79 (14) |

Reading:
- BM25 with synonyms wins clearly only on in_vocab (0.83 vs 0.50 recall@1). On unseen phrasings
  it ties word overlap. The synonym table is fitted to the kind of words the eval uses, so its
  catalog-eval win overstates what it does for real queries.
- Rank fusion of the two did not help on unseen phrasings and is not kept.
- Loading namespace-mates is the change that generalizes: recall on unseen phrasings goes from
  0.62-0.79 to 0.75-0.92 at about 9 to 14 tools loaded.
- No ranker gets past about 0.5 recall@1 on unseen phrasings. The next real gain is likely a
  better description of each namespace in search results or an embedding ranker, not more synonyms.

### End to end, before the namespace default change (40 seeds)

| profile | full (BM25) | no BM25 | +namespaces | +direct | no tool search |
|---|---|---|---|---|---|
| weak | 28/40, $0.0202 | 27, $0.0226 | 30, $0.0197 | 28, $0.0268 | 22, $0.0538 |
| mid | 32, | 32, 7.0 steps vs 6.2 | 33 | 32, $0.0271 | 35, $0.0474 |
| strong | 37 | 37 | 37 | 37, $0.0272 | 38, $0.0447 |

Turning tool search off entirely costs 2.2 to 2.7 times more; it loses 6 paired episodes on weak
but wins 3 on mid and 1 on strong. Core already defers catalogs over 20 tools; I have not changed that.

### End to end, with namespaces on by default (40 seeds)

| family | profile | config | success | 95% CI | mean cost $ | mean steps | mean input tok | cache read | tool errors |
|---|---|---|---|---|---|---|---|---|---|
| tools_catalog | weak | full | 30/40 | 0.60-0.86 | 0.0197 | 5.6 | 13,339 | 0.70 | 0.1 |
| tools_catalog | weak | full-tool_search_bm25 | 27/40 | 0.52-0.80 | 0.0288 | 6.8 | 23,761 | 0.71 | 0.1 |
| tools_catalog | weak | full-tool_search_namespaces | 28/40 | 0.55-0.82 | 0.0202 | 6.2 | 13,912 | 0.71 | 0.2 |
| tools_catalog | mid | full | 33/40 | 0.68-0.91 | 0.0201 | 5.6 | 13,497 | 0.75 | 0.0 |
| tools_catalog | mid | full-tool_search_bm25 | 32/40 | 0.65-0.90 | 0.0292 | 6.8 | 23,361 | 0.77 | 0.0 |
| tools_catalog | mid | full-tool_search_namespaces | 32/40 | 0.65-0.90 | 0.0205 | 6.2 | 14,001 | 0.77 | 0.1 |
| tools_catalog | strong | full | 37/40 | 0.80-0.97 | 0.0202 | 5.4 | 13,504 | 0.76 | 0.0 |
| tools_catalog | strong | full-tool_search_bm25 | 37/40 | 0.80-0.97 | 0.0295 | 6.7 | 23,558 | 0.78 | 0.0 |
| tools_catalog | strong | full-tool_search_namespaces | 37/40 | 0.80-0.97 | 0.0206 | 6.0 | 13,953 | 0.77 | 0.0 |

paired full-tool_search_namespaces vs full (weak): full-tool_search_namespaces wins 0, loses 2
paired full-tool_search_namespaces vs full (mid): full-tool_search_namespaces wins 0, loses 1
paired full-tool_search_namespaces vs full (strong): full-tool_search_namespaces wins 0, loses 0
paired full-tool_search_bm25 vs full (weak): full-tool_search_bm25 wins 0, loses 3
paired full-tool_search_bm25 vs full (mid): full-tool_search_bm25 wins 0, loses 1
paired full-tool_search_bm25 vs full (strong): full-tool_search_bm25 wins 0, loses 0

## Not done yet (next rounds)

- Concise/detailed response switch on tools, with an eval task where long outputs matter.
- Read-only tool calls run in parallel inside one mixed batch (needs a small agent.py change: a
  proposal will follow).
- Deduplicating identical read-only calls (risk: stale reads after a write).
- MCP streamable HTTP transport (stdio client and adapter are done and tested).
