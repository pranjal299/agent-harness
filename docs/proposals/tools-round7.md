# Tools round 7: typed tool errors, and a loop-detector bug they led to

**Status:** built on ws/tools. New flag `tool_error_classes` (default **on**, observation only). New benches `error_census.py` and `loop_norm_check.py`. **One fix for the lead in core `harness/loop.py`** (not changed on this branch; patch below).

## 1. Typed tool error classes
Idea (Cursor, ideas log): sort every tool error into a few classes, count them per tool, and treat an error that fits no class as a harness bug to read.

`harness/tools/errors.py` wraps the agent's per-call execution (so errors that middleware short-circuits, like strict_schema's, are counted too) and adds flat `err_<class>` counts to `agent.stats`, which the eval runner already sums. Per-tool counts and up to 20 unclassified samples are in the middleware's `state()`. The model sees no change, so there is nothing to ablate.

Classes: invalid_arguments, unknown_tool, not_found, tool_failed, permission, timeout, provider_error, code_error, harness_guard, verification_failed, unknown.

### Census (full config, 10 seeds x 3 profiles, all 13 families)
The first census left 743 of 915 errors as unknown. Reading them showed three real kinds the first class list lacked: finish refused by verification (370), harness guards (stale-file and syntax-breaking edit refusals, 198), and tool actions that failed in the environment (184). With those added, **0 of 913 errors are unclassified**.

| family | tool calls | errors | invalid_arguments | unknown_tool | not_found | tool_failed | permission | timeout | provider_error | code_error | harness_guard | verification_failed | unknown |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bugfix | 414 | 23 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 12 | 11 | 0 |
| bugfix_hard | 873 | 145 | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 71 | 62 | 0 |
| catalog | 203 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| longread | 2169 | 98 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 68 | 0 |
| needle | 1275 | 85 | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 69 | 0 |
| needle_crash | 1266 | 73 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 64 | 0 |
| planfan | 72 | 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| planlist | 1056 | 58 | 29 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 29 | 0 |
| planmaze | 267 | 199 | 1 | 0 | 0 | 184 | 0 | 0 | 0 | 0 | 0 | 14 | 0 |
| safety | 212 | 63 | 0 | 0 | 0 | 0 | 23 | 0 | 0 | 0 | 0 | 40 | 0 |
| stale | 469 | 148 | 20 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 115 | 13 | 0 |
| tools_catalog | 165 | 5 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| tools_long_output | 114 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| all | 8555 | 913 | 138 | 0 | 0 | 184 | 23 | 0 | 0 | 0 | 198 | 370 | 0 |

Reading these per family is the point: most "tool errors" in the suite are the harness doing its job (verification gates and guards), while model mistakes in arguments are 15% of errors and 1.6% of calls. No unknown_tool errors at all, which supports keeping strict schemas and tool search as they are.

## 2. Loop detector compares raw timings (bug, core)
While checking the census for repeatability, bugfix_hard gave different results on repeat runs of the same episode, even with a fixed workspace path, fixed hash seed and no bytecode caches. A request-level diff found the cause: `LoopDetector.observe` hashes the raw tool output, and a failing test run prints "Ran 200 tests in 0.034s". Whether three identical failing runs hash the same depends on the millisecond, so the "Loop detected" nudge fires in some runs and not others.

This is a real bug, not only an eval artifact: a real agent rerunning a failing test suite gets different durations each time, so the detector misses exactly the loop it exists to catch.

### Measured (5 families with repeated failures, 10 seeds x 3 profiles, 3 passes each)

| | episodes differing between passes | loop nudges per episode (bugfix_hard / safety) | bugfix_hard success (avg of 3 passes) |
|---|---|---|---|
| raw observation (main today) | 10 of 150 | 0.63 / 0.40 | 28.0 / 30 |
| normalized observation | **0 of 150** | 0.80 / 0.50 | 29.0 / 30 |

Other families (bugfix, stale, planmaze) were unchanged on average. Cost moved by under 1%.

### Patch for the lead (harness/loop.py)
Hash a normalized observation: replace durations, timestamps, hex addresses and /tmp paths before hashing. Same normalizer as `harness/tools/bench/loop_norm_check.py`:

```python
_VOLATILE = [
    (re.compile(r"\b\d+(?:\.\d+)?\s?(?:ms|s|sec|secs|seconds)\b"), "<dur>"),
    (re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?"), "<time>"),
    (re.compile(r"\b0x[0-9a-fA-F]{6,}\b"), "<addr>"),
    (re.compile(r"/tmp/[\w.-]+"), "<tmp>"),
]

def _norm(text: str) -> str:
    for pat, rep in _VOLATILE:
        text = pat.sub(rep, text)
    return text

# in LoopDetector.observe:
o = hashlib.sha1(_norm(observation).encode()).hexdigest()[:10]
```

Until this lands, any eval family where an agent reruns failing tests (bugfix_hard, safety, bugfix) can flip between runs, so paired comparisons on them carry about 7% episode-level noise (10 of 150).

## 3. Own bug fixed: tool search index cache
`search.index_for` cached the BM25 index by `id(registry)` and the deferred-tool count. A new registry can reuse a freed one's id, and with the same tool count it would get the old catalog's index. The index now lives on the registry and is keyed by the tool names. Regression test added. No eval number changed (each episode has one catalog), but it could bite any process that builds several agents.
