# Tools round 123: result_scope_line

**Problem.** A list tool answers with one page (30 orders, has_more, total_count 137) and the harness may then show
only 25 of those 30. A model that sees 25 rows answers "there are 30" or "none above $500" for the whole set. Agents
rarely page (production finding in the ideas log); one study of a production archive search (2610.32110) found
overclaims fell from 100% to 8% when results stated their own scope (bundled with behaviour instructions).

**Change.** `harness/tools/scopeline.py`, flag `result_scope_line` (on by default). For read-only outside tools it reads
the raw result's scope before shaping: records returned, a service total (total, total_count, count beside paging,
hits.total.value...), lower-bound or estimate flags (relation gte, incomplete_results, approximate), more pages
(has_more, a non-empty next cursor/token/link one level down, total above the list), or exactly the requested limit
returned with nothing saying it is the end. After shaping it reads the harness's own cut. When the service's answer is
partial, one line follows: how many records are in view of how many returned, the service's total or bound, and that
counts, none/all/only and largest/smallest answers cover only those records. Complete answers, harness-only cuts (they
already have the shaping note) and results without a single record list get nothing. Only numbers and fixed words.

**Bench** (`python3 -m harness.tools.bench.scope_line`): simulated list services in different paging styles, two
whole-set questions each (count, largest amount). Agents: literal (answers from rows in view), careful (also reads
paging fields itself and pages on), careful plus the line.

| set | literal | careful | careful + line | lines on complete results | partial with no line |
|---|---|---|---|---|---|
| dev, 7 services (5 partial) | 4/14 | 12/14 | 14/14 | 0 | 0 |
| held-out 1, 7 services (4 partial) | 4/14 | 13/14 | first run 10/14 (agent bug, below), after fixes 13/14 | 0 | first run 1, then 0 |
| held-out 2, 6 services (4 partial), written before the fixes were run, run once | 4/12 | 7/12 | 10/12 | 0 | 1 |

Held-out 1's first run exposed a module miss (Slack's response_metadata.next_cursor: paging fields are now read from
any object one level down, not a fixed list) and two bench flaws: the line agent ignored fields the careful agent read
(it is now the careful agent plus the line), and the limit-only service could not be paged. Held-out 2's miss: a
meta.pagination.total_pages two levels down, not fixed. Where the line adds over a careful agent: a list cut at exactly
the requested limit with no paging fields, and paging styles the agent's own reading doesn't know.

Also changed: the consistency bench's "benign result unchanged" check now ignores scope lines (that check is about
its own notes; the scope line on those paged results is correct).

**Checks.** Suite 1,133 OK; efficiency clean; 18-family ablation full vs -result_scope_line identical (138/162, cost
25.273, 3,613 steps, 0 lines); tools_catalog identical.

**Limits.** Simulated agents; how a real model reacts is unmeasured. Paging fields deeper than one level, and
page-number styles (total_pages), are missed. A list cut by the harness below a complete service answer relies on
the shaping note.
