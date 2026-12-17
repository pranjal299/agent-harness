# Tools round 9: efficiency regression check for the tool families

**Status:** built on ws/tools. `harness/tools/bench/efficiency.py`, baseline `efficiency_baseline.json`, tests `tests/test_tools_efficiency.py`. No flag: it is a test, not a harness feature.

## Idea
From the ideas log (papers and benchmarks): scaffold changes often raise tokens, turns or tool calls without raising success, so pin them in CI. Round 7's loop-detector finding showed why repeatability comes first; the two tool families have no test timings in their outputs, and two baseline writes in separate processes were byte-identical.

## What it does
For tools_catalog and tools_long_output, 20 seeds x 3 profiles, full config, it pins success and the mean input tokens, steps, tool calls and cost. The test fails if success drops by more than 1 of 20, or any mean rises more than 5%. Getting cheaper never fails; run `python -m harness.tools.bench.efficiency --update` to lock a gain in, or to accept an intended cost. Runtime is about 3 seconds.

## Does it catch real regressions?
Checked by running ablated configs against the baseline:

| config | flagged |
|---|---|
| full (A/A) | nothing |
| full-result_shaping | long_output weak and mid: input tokens +9 to 11%, cost +8 to 10% |
| full-tool_search | catalog all profiles: cost +118 to 171%; weak success 16 to 11 |
| full+code_chaining_hint | catalog: tool calls +17 to 82%; weak success 16 to 11 |
| full-strict_schema | nothing (its value shows on argument mistakes in arg_fuzz, not on these families) |

The chaining row shows one limit: tool calls made inside a run_code script are counted like any other, so a change that moves calls into scripts trips the tool-call metric even when cost falls. That case should be accepted with `--update`, not loosened in the check.

## Suggestion for ws/evals and the lead
The same check would suit every family whose outputs are repeatable. Families that print test timings need the round 7 loop-detector fix first, or they will fail at random.
