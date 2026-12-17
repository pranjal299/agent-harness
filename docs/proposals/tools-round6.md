# Tools round 6: tool description quality

**Status:** built on ws/tools. New flag `mcp_description_lint` (default **on**, warnings only). New bench `harness/tools/bench/description_quality.py`.

## Question
Does the quality of a tool's description change whether the agent finds the right tool? Real MCP servers often ship one-line or empty descriptions ("Tool for the X service."), and Anthropic's tool-writing guide treats descriptions as the main lever.

## How it was measured
The sim model's wrong-tool rate does not read descriptions, so an episode eval would only show what the sim assumes. Instead, the bench rebuilds the 150-tool catalog with weaker descriptions and measures tool search recall on the same query sets as round 1 (in_vocab 12 queries, held_out 24, frozen 24), using the default ranker (BM25 with synonyms) and namespace expansion.

## Results

| descriptions | query set | n | recall@1 | recall@5 | with namespaces (avg tools loaded) |
|---|---|---|---|---|---|
| full | in_vocab | 12 | 0.83 | 0.92 | 0.92 (10) |
| full | held_out | 24 | 0.46 | 0.67 | 0.88 (9) |
| full | frozen | 24 | 0.46 | 0.67 | 0.75 (9) |
| vague | in_vocab | 12 | 0.67 | 0.92 | 0.92 (8) |
| vague | held_out | 24 | 0.33 | 0.75 | 0.83 (8) |
| vague | frozen | 24 | 0.33 | 0.54 | 0.62 (8) |
| empty | in_vocab | 12 | 0.67 | 0.92 | 0.92 (8) |
| empty | held_out | 24 | 0.33 | 0.75 | 0.83 (8) |
| empty | frozen | 24 | 0.33 | 0.54 | 0.62 (8) |
| no_names | in_vocab | 12 | 0.83 | 1.00 | 1.00 (5) |
| no_names | held_out | 24 | 0.33 | 0.75 | 0.75 (4) |
| no_names | frozen | 24 | 0.38 | 0.71 | 0.71 (4) |

- Thin descriptions ("vague" and "empty" score the same) drop recall@1 on new phrasings from 0.46 to 0.33. On the frozen set, recall@5 drops from 0.67 to 0.54, and recall with namespace loading from 0.75 to 0.62. That is about 3 more misses in 24 queries.
- Names carry about as much as descriptions: opaque names with full descriptions also drop recall@1 to 0.33–0.38, and they lose namespace loading, since groups come from name prefixes.
- n is small (24 queries per set), so read these as direction and rough size, not precise effects.

## What was built
`mcp_description_lint` adds load-time warnings to `LoadedServers.warnings`, beside the round 4 sanitize warnings:
- a description under `mcp_description_lint.min_words` words (default 5),
- a description that only repeats the tool name,
- required parameters with no description.

It changes nothing the agent sees, so it has no effect on episode evals, and needs no ablation. The point is to tell whoever configures a server which tools are likely to be missed by search or mis-picked, so they can fix or wrap them. On the synthetic 150-tool catalog it flags 74 tools, mostly for undocumented required parameters (that catalog never documents parameters).

## Not built
Rewriting thin descriptions automatically (for example with a model) was considered. The harness can't check a rewrite is accurate, and a wrong description is worse than a thin one, so the lint stops at warning.

## Suggestion for ws/evals
If a real-model eval track appears, a paired run on the tools_catalog task with full vs vague descriptions would measure the wrong-tool effect directly; the sim can't.
