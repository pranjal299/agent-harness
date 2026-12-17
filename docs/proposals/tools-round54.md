# Tools round 54: MCP description smells, and saying when a tool may change data

## Why
"From Docs to Descriptions" (arXiv 2602.18914) sorted the description problems of 10,831 MCP servers into 18
smells. Repaired descriptions raised the odds of a server being picked from 20% to 72% against equivalent
servers; by dimension, functionality +11.6%, accuracy +8.8%, information completeness +5.9% (which includes
missing side effects). Repeated names were the commonest smell (73% of servers). Their repairs used an LLM
reading the server's code; most smells need a reader.

## What changed
- harness/tools/mcp_lint.py: rule-based checks for the smells a rule can decide (no or name-only description,
  short description, generic name, repeated name across servers, parameters with no description or type, no
  return value, side effects never stated, no trigger condition, clutter over 1,200 characters).
- The existing `mcp_description_lint` flag (load-time warnings, round 11) now also writes every MCP tool's
  smells to .harness/mcp-lint.json by server and tool. Reports only.
- New flag `mcp_effect_disclosure` (on): an MCP tool that is not marked read-only and whose description never
  says what it changes gets one line at load time, "[harness] Not marked read-only, so it may change data."
  (plus "its server says it may delete or overwrite" or "repeating a call repeats the effect" when the server
  set those hints). About 14 tokens. Applied in mcp_config.prepare_tool, so refreshed tools get it too; a
  refresh compares the server's own text without it, so no false "updated" notice.
- harness/tools/search.py: lines starting with [harness] are not indexed by tool search.

## Evidence (harness/tools/bench/mcp_lint.py, no model)
```
1a. Agreement with hand labels (40 specs)
smell                       labelled precision  recall
no_description                     7      1.00    1.00
short_description                 11      1.00    0.73
generic_name                      12      0.92    0.92
params_undocumented               15      1.00    1.00
param_type_missing                 2      1.00    1.00
no_returns                        21      1.00    1.00
side_effects_undocumented          5      1.00    0.80
no_trigger                        26      0.96    1.00
1b. Held out (12 specs, labelled after the rule fixes)
smell                       labelled precision  recall
no_description                     2      0.50    0.50
short_description                  4      0.67    0.50
generic_name                       3      1.00    0.67
params_undocumented                4      1.00    1.00
param_type_missing                 0      1.00    1.00
no_returns                         6      1.00    0.83
side_effects_undocumented          2      1.00    1.00
no_trigger                         8      1.00    1.00

2. Bench catalog (150 tools): tools hit per smell
  no_description              65
  short_description           48
  generic_name                0
  params_undocumented         150
  param_type_missing          0
  no_returns                  101
  side_effects_undocumented   22
  no_trigger                  150
  disclosure lines: 22 tools, about 302 tokens in all

3. Search recall (recall@1 / recall@5)
  in_vocab  n=12  plain 0.83 / 0.92   with lines 0.83 / 0.92
  held_out  n=24  plain 0.46 / 0.67   with lines 0.46 / 0.67
  frozen    n=24  plain 0.46 / 0.67   with lines 0.46 / 0.67
```

How to read it:
- 1a is the 40 specs the rules were developed against; three rule gaps found there were fixed (browser verbs
  as effects, "use only" as a trigger) and one tried fix was reverted after the held-out set showed it wrong.
- 1b is 12 specs labelled after that. Parameters, returns, side effects and trigger checks held up (precision
  1.00). The word-count checks are weak: my labels call a 6 or 7 word description short, the rule's cutoff is
  under 6, and "Does the task." is not caught as name-only (no stemming). These only feed the report, so I left
  the cutoffs alone rather than tune them to 12 examples.
- Search: the first version of the line was indexed, and recall@1 fell from 0.83 to 0.67 (in_vocab) and from
  0.46 to 0.33 (held_out), because the same words on many tools pull the right one down. With [harness] lines
  left out of the index, recall is unchanged on all three query sets.
- What this bench cannot show is whether the line changes what a real model calls; the paper's +5.9% for
  information completeness is the only evidence, and it bundles parameters and returns with side effects. A
  real-model check waits on an API key, like the other real-model runs.
- Ablation (bugfix, safety, stale, tools_catalog; mid and strong; 3 seeds): 23/24, cost 0.6838, 229 steps with
  either flag on or off, since no eval family loads an MCP server.
- Suite 584 OK; efficiency check clean.

## For the lead
- No core change needed. If the evals workstream adds a family with MCP servers, it is the place to measure
  `mcp_effect_disclosure` with a real model.
