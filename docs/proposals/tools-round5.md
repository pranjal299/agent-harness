# Tools round 5: code chaining vs per-step tool search

**Status:** built on ws/tools, behind `code_chaining_hint` (default **off**). Proposal for the lead: keep it off by default; consider turning it on per model profile once real-model evals exist.

## Idea
From the ideas log (Glean "code mode", Vercel small core toolset): instead of loading each catalog tool and calling it as its own model step, let the model chain several catalog tools inside one `run_code` script, returning only what it prints. The harness already exposes every registry tool, deferred ones included, as `tools.<name>(**args)` inside `run_code`. What was missing is any signal telling the model that this is an option for catalog tools.

## What changed
- `harness/tools/search.py`: new flag `code_chaining_hint` (area tools, default off).
- `harness/tools/meta.py`: when `code_mode` and the flag are both on, `search_tools` results end with one line suggesting chaining catalog tools in one `run_code` script and printing only what is needed.
- `harness/tools/bench/catalog_task.py` (tools_catalog, 150 tools):
  - Oracle chain path: when `run_code` exists and the hint is visible, it searches the remaining step tools, then emits one script (find, create, send). Catalog confusion is drawn per tool inside the script, and the sim's code-bug perturbation still applies to `run_code`.
  - **Stricter check:** success now needs exactly one correct invoice sent. A duplicate send is double billing and fails. This changes the tools_catalog baseline relative to rounds 1 to 4 (older numbers are not comparable).
- Test: `test_chaining_hint_only_with_flag_and_code_mode`.

## Results (tools_catalog, 40 seeds, paired)

| profile | full | full+code_chaining_hint | full-code_mode | full-tool_search |
|---|---|---|---|---|
| weak | 30/40, $0.0204, 5.6 steps | 27/40, $0.0201, 4.4 steps | 30/40 (same as full) | 22/40, $0.0549 |
| mid | 33/40, $0.0208 | 36/40, $0.0181, 3.8 steps | 33/40 | 35/40, $0.0483 |
| strong | 37/40, $0.0207 | 38/40, $0.0173, 3.5 steps | 37/40 | 38/40, $0.0458 |

Paired wins/losses, chaining vs full: weak 5/8, mid 5/2, strong 1/0.

The 8 weak losses all end with code bugs followed by repeated errors (14 code_bug and 19 repeat_error events across them): one bad line in a three-step script costs the whole chain, and the weak profile doesn't recover well. `full-code_mode` is identical to full because the oracle only uses `run_code` for catalog work when the hint is visible.

## Interpretation
- For mid and strong profiles, chaining cuts steps by about 30 to 35% and cost by 13 to 16%, with a small success gain.
- For the weak profile it is a net loss in success.
- This is an upper bound on benefit: the oracle always chains when the hint is visible. A real model may ignore the hint, which would shrink both the gain and the harm.
- Tool search itself stays clearly worth it: without it cost is 2.2 to 2.7× higher, and weak success falls to 22/40.

## Recommendation
Keep `code_chaining_hint` off by default. If the lead adds per-profile defaults, it is a reasonable on-switch for stronger models. Worth re-measuring with a real model, since the sim's code-bug rate is a guess.

## Side notes
- `full-code_mode` has the same outcomes as full but is about 3% cheaper on this family, since the `run_code` schema leaves the prompt. Code mode only pays off where something actually uses it.
- Without tool search, mid and strong win 2 and 1 paired episodes (every tool visible, no search misses) at more than twice the cost; weak loses 8. Deferred loading stays on.

## Raw table
| family | profile | config | success | 95% CI | mean cost $ | mean steps | mean input tok | cache read | tool errors |
|---|---|---|---|---|---|---|---|---|---|
| tools_catalog | weak | full | 30/40 | 0.60-0.86 | 0.0204 | 5.6 | 14,071 | 0.70 | 0.1 |
| tools_catalog | weak | full+code_chaining_hint | 27/40 | 0.52-0.80 | 0.0201 | 4.4 | 11,335 | 0.63 | 1.2 |
| tools_catalog | weak | full-code_mode | 30/40 | 0.60-0.86 | 0.0197 | 5.6 | 13,276 | 0.70 | 0.1 |
| tools_catalog | weak | full-tool_search | 22/40 | 0.40-0.69 | 0.0549 | 6.8 | 57,203 | 0.74 | 0.1 |
| tools_catalog | mid | full | 33/40 | 0.68-0.91 | 0.0208 | 5.6 | 14,165 | 0.75 | 0.0 |
| tools_catalog | mid | full+code_chaining_hint | 36/40 | 0.77-0.96 | 0.0181 | 3.8 | 9,426 | 0.64 | 0.3 |
| tools_catalog | mid | full-code_mode | 33/40 | 0.68-0.91 | 0.0202 | 5.6 | 13,519 | 0.75 | 0.0 |
| tools_catalog | mid | full-tool_search | 35/40 | 0.74-0.95 | 0.0483 | 5.0 | 42,290 | 0.76 | 0.0 |
| tools_catalog | strong | full | 37/40 | 0.80-0.97 | 0.0207 | 5.4 | 14,027 | 0.76 | 0.0 |
| tools_catalog | strong | full+code_chaining_hint | 38/40 | 0.83-0.99 | 0.0173 | 3.5 | 8,605 | 0.63 | 0.1 |
| tools_catalog | strong | full-code_mode | 37/40 | 0.80-0.97 | 0.0200 | 5.4 | 13,292 | 0.76 | 0.0 |
| tools_catalog | strong | full-tool_search | 38/40 | 0.83-0.99 | 0.0458 | 4.3 | 36,662 | 0.74 | 0.0 |

paired full+code_chaining_hint vs full (weak): full+code_chaining_hint wins 5, loses 8
paired full+code_chaining_hint vs full (mid): full+code_chaining_hint wins 5, loses 2
paired full+code_chaining_hint vs full (strong): full+code_chaining_hint wins 1, loses 0
paired full-code_mode vs full (weak): full-code_mode wins 0, loses 0
paired full-code_mode vs full (mid): full-code_mode wins 0, loses 0
paired full-code_mode vs full (strong): full-code_mode wins 0, loses 0
paired full-tool_search vs full (weak): full-tool_search wins 0, loses 8
paired full-tool_search vs full (mid): full-tool_search wins 2, loses 0
paired full-tool_search vs full (strong): full-tool_search wins 1, loses 0
