# Tool layer, round 2: result shaping for catalog and MCP tools

Branch `ws/tools`. New module `harness/tools/shaping.py`, eval task
`harness/tools/bench/long_output_task.py` (family `tools_long_output`).

## The gap

The core caps and fences results only for its own content tools (read_file, bash, grep,
call_tool, run_code, list_dir). A catalog or MCP tool called directly by name goes into context
uncapped, and is not fenced as untrusted data although a third party wrote it. That covers
every catalog under the tool-search threshold and every tool loaded by search in direct mode.

## Switches

| switch | default | what it does |
|---|---|---|
| `concise_default` | on | fills `response_format="concise"` when a tool offers it and the model leaves it out |
| `result_shaping` | on | for direct calls to catalog/MCP tools: drop empty JSON fields, keep the first 25 items of long lists with a note, apply the output cap, fence as untrusted data; when a read-only tool that offers `response_format` goes over the cap in detailed form, run it again concise instead of cutting it off (`result_shaping.auto_concise`); the truncation note suggests `response_format="concise"` when the tool has it |

Suggested core change: put catalog and MCP tool names through `_postprocess` too (cap and
injection fence), and give middleware a hook that runs before the cap, so JSON trimming happens
before truncation and `result_shaping` only adds what the core lacks.

## Results (40 seeds per profile, paired)

The task: refund a named customer's latest blender order, with look-alike customers who also
bought blenders. Detailed results carry notes, addresses and activity logs. The simulated model
never sets `response_format` unprompted, and follows a note suggesting it with probability
1 - p_hallucinate, so the concise effect is an upper bound.

| family | profile | config | success | 95% CI | mean cost $ | mean steps | mean input tok | cache read | tool errors |
|---|---|---|---|---|---|---|---|---|---|
| tools_long_output | weak | full | 25/40 | 0.47-0.76 | 0.0156 | 3.9 | 8,580 | 0.62 | 0.1 |
| tools_long_output | weak | full-concise_default | 25/40 | 0.47-0.76 | 0.0159 | 3.9 | 8,730 | 0.62 | 0.1 |
| tools_long_output | weak | full-concise_default@result_shaping.auto_concise=false | 24/40 | 0.45-0.74 | 0.0312 | 4.4 | 20,347 | 0.59 | 0.1 |
| tools_long_output | weak | full-result_shaping | 25/40 | 0.47-0.76 | 0.0172 | 3.9 | 9,916 | 0.62 | 0.1 |
| tools_long_output | weak | full-result_shaping,concise_default | 25/40 | 0.47-0.76 | 0.0443 | 3.9 | 26,416 | 0.54 | 0.1 |
| tools_long_output | mid | full | 31/40 | 0.62-0.88 | 0.0164 | 3.9 | 9,202 | 0.66 | 0.1 |
| tools_long_output | mid | full-concise_default | 31/40 | 0.62-0.88 | 0.0167 | 3.9 | 9,377 | 0.66 | 0.1 |
| tools_long_output | mid | full-concise_default@result_shaping.auto_concise=false | 29/40 | 0.57-0.84 | 0.0336 | 4.5 | 21,725 | 0.64 | 0.1 |
| tools_long_output | mid | full-result_shaping | 31/40 | 0.62-0.88 | 0.0173 | 3.9 | 9,761 | 0.66 | 0.1 |
| tools_long_output | mid | full-result_shaping,concise_default | 31/40 | 0.62-0.88 | 0.0464 | 3.9 | 27,789 | 0.60 | 0.1 |
| tools_long_output | strong | full | 38/40 | 0.83-0.99 | 0.0169 | 4.0 | 9,567 | 0.69 | 0.0 |
| tools_long_output | strong | full-concise_default | 38/40 | 0.83-0.99 | 0.0172 | 4.0 | 9,762 | 0.69 | 0.0 |
| tools_long_output | strong | full-concise_default@result_shaping.auto_concise=false | 36/40 | 0.77-0.96 | 0.0352 | 4.7 | 22,577 | 0.68 | 0.0 |
| tools_long_output | strong | full-result_shaping | 38/40 | 0.83-0.99 | 0.0170 | 4.0 | 9,605 | 0.69 | 0.0 |
| tools_long_output | strong | full-result_shaping,concise_default | 38/40 | 0.83-0.99 | 0.0486 | 4.0 | 29,165 | 0.63 | 0.0 |

paired full-result_shaping vs full (weak): full-result_shaping wins 0, loses 0
paired full-result_shaping vs full (mid): full-result_shaping wins 0, loses 0
paired full-result_shaping vs full (strong): full-result_shaping wins 0, loses 0
paired full-concise_default vs full (weak): full-concise_default wins 0, loses 0
paired full-concise_default vs full (mid): full-concise_default wins 0, loses 0
paired full-concise_default vs full (strong): full-concise_default wins 0, loses 0
paired full-result_shaping,concise_default vs full (weak): full-result_shaping,concise_default wins 0, loses 0
paired full-result_shaping,concise_default vs full (mid): full-result_shaping,concise_default wins 0, loses 0
paired full-result_shaping,concise_default vs full (strong): full-result_shaping,concise_default wins 0, loses 0
paired full-concise_default@result_shaping.auto_concise=false vs full (weak): full-concise_default@result_shaping.auto_concise=false wins 0, loses 1
paired full-concise_default@result_shaping.auto_concise=false vs full (mid): full-concise_default@result_shaping.auto_concise=false wins 0, loses 2
paired full-concise_default@result_shaping.auto_concise=false vs full (strong): full-concise_default@result_shaping.auto_concise=false wins 0, loses 2

Reading:
- With neither switch (what the core does today for these tools), cost is 2.7 to 2.9 times
  higher with the same success. Either switch alone brings it back down; they overlap here
  because both end with concise results.
- Plain truncation is the trap. In a first version without the concise re-run and without the
  steering note, truncation cut the needed record off and success fell from 25-38/40 to
  12-15/40 (13 to 23 paired losses). The note recovered most of that; the concise re-run
  recovers the rest (`full-concise_default@result_shaping.auto_concise=false` vs `full`: 1 to
  2 paired losses, about twice the cost).
- Rot in this simulator rarely bites at these sizes, so the measured gain is cost, not success.
- Neither switch changes anything on bugfix (30/30 everywhere, 0 paired differences), once the
  stale bytecode problem is removed (see `tools-stale-bytecode.md`).

Not measured: the untrusted-data fence on MCP results. The injection family uses core tools;
an MCP-result injection eval would show it.
