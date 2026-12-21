# Tools round 104: the broken-result check looks inside page and query echoes (`result_consistency_check`)

## What changed
Round 97 compared call arguments with fields at the top level of an MCP or HTTP result, and with the records of the result's one list. Its held-out set missed one case: a page number echoed inside a `meta` object. Many APIs echo the request that way, in `meta`, `pagination`, `page_info`, `query`, `params`, `request` or `filters`. This round extends the existing check in harness/tools/consistency.py; there is no new flag.
- **Argument echoes:** an argument is now also compared with a same-named field inside one of those echo objects.
- **Count fields:** a count field inside them (`meta.count`) is checked against the result's list, like a top-level count.
- **Paging inside echo objects:** paging fields there (cursor, has_more, page) mean the count can be a total, so no count note is added.
- **Paging links:** JSON:API or HAL links with next, prev or last mean the same.

## Evidence
Bench `harness/tools/bench/result_consistency.py`, through the real MCP client and a fixture server. Flag off, every set noted 0 faults.

| Set | Faults noted, flag on | Normal results noted, flag on |
|---|---|---|
| Round 97 main set | 9 of 9 | 0 of 15 |
| Round 97 held-out set | 5 of 5 (was 4 of 5; the miss was `meta.page`) | 0 of 10 |
| New held-out set, first run | 4 of 4 | 1 of 6 |
| New held-out set, after the links fix | 4 of 4 | 0 of 6 |

The new held-out set was written after the change and run once. Its faults are a pagination echo showing another page, a query echo showing the default filter, a `meta.count` mismatch, and a request echo with another id. The one false note on its first run was a `meta.count` total beside a `links.next` paging link. After that fix, this set no longer counts as unseen.

- **Evals:** 18-family ablation, 3 profiles x 3 seeds: full 138/162, cost 25.273, 3,613 steps, identical without the flag. 0 notes fired in 324 episodes.
- **Suite:** 1,034 tests OK (1 skipped); efficiency check clean.

## Limits
- Only one level of echo object is read, and only under the listed names.
- A server that echoes a normalized form of an argument that isn't a prefix or case change will draw a note. One example is an id with its prefix stripped.
