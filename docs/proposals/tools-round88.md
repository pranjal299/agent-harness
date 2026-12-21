# Tools round 88: per-call overhead of the tool wrappers

**No flag** (same behavior, less work). **Files:** harness/tools/base.py (`ToolRegistry.version`,
`registry_unchanged`), the `_wrap_all` of ledger, policy, redact, retry, breaker, error_steps, sandbox,
provenance and taint, `SchemaPins._sync`, harness/tools/bench/call_overhead.py,
tests/test_tools_registry_version.py.

## Why

Nine middleware wrap tool functions and re-walk the whole registry before every call, so tools added
later (an MCP list change, a catalog unlock) are wrapped too. A profile of 300 calls with the 150-tool
catalog showed the walks (with `is_source` called 50,400 times) as the largest cost after the effect
ledger's fsyncs. The registry now carries a version that only an `add` changes; each walker skips when it
has already seen that registry at that version.

## Results

Per-call time of `_execute_call` on a read-only catalog tool, HarnessConfig.full(), 300 calls after 20
warm-up calls (read-only, so no ledger fsyncs in the numbers):

| catalog size | before | after |
|---|---|---|
| 5 | 0.157 ms | 0.132 ms |
| 150 | 0.274 ms | 0.152 ms |
| 500 | 0.615 ms | 0.176 ms |
| 2,000 | 1.890 ms | 0.308 ms |

Small next to model latency; it matters for code-mode scripts that call tools in loops and for large
gateway-style catalogs (the ideas log's PayPal gateway has 2,264 tools). What is left at 2,000 tools is
other per-call work that still scales with the catalog, not yet traced.

18 families with the full config: 138/162, cost 25.273, 3613 steps (same as before). Suite 955 OK;
efficiency check clean. A new test checks that a tool added mid-run is still wrapped (the provenance
check still blocks an injected send through it).

## For the lead

Nothing to change in core files. Any new middleware that wraps tool functions should start its
`_wrap_all` with `if registry_unchanged(self, agent.registry): return`. Code that swaps a tool must go
through `registry.add`, never `registry._tools`.
