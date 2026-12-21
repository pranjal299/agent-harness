# Tools round 107: tool_subset, a usage-based tool subset arm

From the lead's intake 33 list for ws/tools, after Specialization by Subtraction (CUHK, arXiv 2612.08852).

## What it does
Flag `tool_subset` (default on, inert): with `tool_subset.keep` (names or globs) set, every tool not in the list
is left out of the offered list for the whole run, and a call to a left-out tool is refused with the offered
list. `finish` is always kept, and catalog tools behind tool search are untouched. The list is fixed for the
run, so the prompt cache is unchanged. `ToolRegistry.hidden` (harness/tools/base.py) holds the left-out names.

Helpers in harness/tools/subset.py: `calls_from(records)`, `pick(counts, deps, min_calls)` (called tools plus
dependencies: edit_file needs read_file, and so on), and `adopt(full, subset)`, the paper's rule: cheaper on
development runs, and no task that the full list solved is lost.

## Evals (harness/tools/bench/tool_subset.py; raw output in tools-round107-subset.json)
Picked from development seeds 0-2 (18 families x weak/mid/strong, full tool list), checked on held-out seeds
100-102. Runs are paired in the same workspace path.

| arm | offered schema tokens | dev solved | dev cost | adopt? | held solved | held cost | held W/L vs full |
|---|---|---|---|---|---|---|---|
| full | 1386 | 138/162 | 25.276 | | 138/162 | 25.826 | |
| one list for the suite (20 tools) | 1292 | 138/162 | 25.111 (-0.7%) | yes | 138/162 | 25.675 (-0.6%) | 0/0 |
| one list per family (3-7 tools) | 432 mean | 138/162 | 23.750 (-6.0%) | yes | 140/162 | 24.337 (-5.8%) | 2/0 |

On held-out seeds the per-family arm refused 10 calls to left-out tools, and no task was lost. The 2 wins are
within noise. One list for the whole suite saves little, because almost every tool is used by some family.
Savings are small in dollars because schema tokens are mostly cache reads, but each removed tool is gone from
every request.

Suite 1051 OK (1 skipped), efficiency clean, 18-family ablation full vs -tool_subset identical (138/162,
25.273, 3613 steps), since no list is set by default.

## Also fixed: the tools ablation runner
harness/tools/bench/ablate.py replaced tempfile.mkdtemp with a fixed-path function that took only `prefix`.
Since round 96 autorun calls mkdtemp(prefix=..., dir=...), so every episode in that runner ended as a harness
bug. Only the episode workspace (prefix "ev-") now gets the fixed path. evals/ablate (the lead's) was not
affected. Test: tests/test_tools_subset.py RunnerTest.

## Suggestion for the lead
A per-deployment list is a setting, not a default: the same tools are needed by a different kind of task.
I suggest a preset field (for example, a family or deployment profile carrying its keep list), picked and
adopted with the helpers here, then frozen. A real-model check should come before any preset uses it, since
the simulated model always adapts to the offered list.
