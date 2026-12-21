# Tools round 97: results that are wrong but look fine (`result_consistency_check`)

## Problem
An MCP or HTTP result can come back as a success and still be broken: cut off mid-JSON, not valid JSON, about a different record, page or filter than the call asked for, a count that does not match its list, or missing a field the same tool always returned. The tool-response interruption study in the ideas log (Tongji / Shanghai AI Lab / NTU, Dec 21) injected nine fault types; untrained models handled about half, and most failures happened before the model noticed. Timeouts, rate limits and server errors already have handling here (error classes, transient retry, unflagged errors); this round covers the faults that arrive looking like data.

## Change (harness/tools/consistency.py)
The check runs on the raw result of MCP and other external tools, before the harness shapes or truncates it. It adds at most three `[harness]` lines after the result and changes nothing else. A strange result can still be the right one, so nothing is turned into an error.
- **Not JSON:** text that starts with `{` or `[` and does not parse. The note says whether the text ended early or broke partway.
- **Not what was asked:** a call argument that is also a field of the result (top level, or every record of its one list) with a different value. Only identifier-like values are compared. Case differences, numbers versus strings, date prefixes and aliases such as "me" or "latest" count as matches.
- **Count does not match:** `count`, `num_results` or similar next to exactly one list, with no paging fields present.
- **Field missing or changed type:** per tool and per set of argument names, it remembers the fields of earlier object results. A field present in every earlier result (at least two) that is now missing or has changed type gets named, along with any new fields as a likely rename.

## Evidence
- **Bench** `harness/tools/bench/result_consistency.py`, through the real MCP client and a fixture server: 9 faults and 15 normal results.
  - Flag off: 0 of 9 faults noted.
  - Flag on: 9 of 9 faults noted, and 0 of 15 normal results.
- **Held-out set**, written after the checks were built and run once: 4 of 5 faults noted, and 0 of 10 normal results.
  - The miss is a page number nested inside a `meta` object. Only the top level and one list are compared.
- **18-family ablation**, 3 profiles x 3 seeds: full 138/162, cost 25.273, 3,613 steps. Identical without the flag, and 0 notes fired in 324 episodes.
- **Suite and efficiency:** 1,008 tests OK (1 skipped); efficiency check clean.

## Limits
- Nested fields such as `meta.page` are not compared.
- A field that is legitimately optional and happened to appear in the first two results will be named when it is absent. Null counts as present.
- The model still has to act on the note. The tool-response study says untrained models mostly don't notice, which is the case for adding the line, but the effect on success is not measured here.

## Core bug found while building the fixture (for the lead)
`harness/repair.py` `validate()` does `_TYPES.get(spec.get("type", ""))`. JSON Schema and MCP allow `"type": ["integer", "string"]` (and `["string", "null"]` is common). A list is unhashable, so every call to such a tool fails with "Error: TypeError: unhashable type: 'list'", before the tool runs. Suggested fix, in the lead's file:

```python
ty = spec.get("type", "")
names = ty if isinstance(ty, list) else [ty]
if v is None and "null" in names:
    continue
py = []
for n in names:
    t = _TYPES.get(n) if isinstance(n, str) else None
    if t:
        py.extend(t if isinstance(t, tuple) else (t,))
if not py or isinstance(v, tuple(py)):
    continue
```

Then keep the existing coercions for a single type only. The tool-layer validator (`harness/tools/schema.py`, used by strict args) already handles type lists. The fixture avoids the union type so the bench runs on main as it stands.
