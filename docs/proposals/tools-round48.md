# Tools round 48: one token budget for a turn's tool results (flag `tool_batch_budget`)

## Why

Each tool result is capped on its own (2,000 tokens), but a model that fans out in one turn (a dozen
read_file or grep calls, which the parallel read-only batch makes cheap) can still add 15,000 to 25,000
tokens in one step. Those tokens stay in the history and are paid again on every later turn until
compaction. Claude Code and other harnesses keep a per-message aggregate cap beside the per-result one
(Arize, "Context management in agent harnesses", cross-harness code reading, no ablations).

## What changed

`harness/tools/batch_budget.py`, middleware `BatchBudget`, in `before_turn` (before the results are first
sent):
- adds up the results of the turn that just ran; when they pass `tool_batch_budget.tokens` (default
  10,000) it shares the budget by water filling: results under the fair share stay whole, the largest are
  cut to the rest, never below `tool_batch_budget.floor` (300) tokens;
- a cut result keeps its head (at a line break), its untrusted-data fence, and one line naming the file
  with the full text: the core's spill file when the core already saved it (the core's own truncation note
  gives way), otherwise a new file under .harness/spill/, marked as read for edit staleness;
- errors are never cut, and a single result is left to the single-result cap;
- each result is judged once, so the prompt prefix never changes after it was sent (no cache break), and
  the cut depends on sizes, not on which parallel call finished first.

## Results

Bench (harness/tools/bench/batch_budget.py): a model reads all 12 modules of a package in one turn to find
the one that defines a function at a random line, then greps the saved file if the definition was cut.
60 trials per arm.

| arm | tokens added by survey turn | found in first view | extra calls | input over the next 20 turns |
|---|---|---|---|---|
| no batch budget (before) | 20756 | 60/60 | 0.00 | 415120 |
| budget 10000 (default) | 9764 | 27/60 | 0.55 | 201095 |
| budget 6000 | 5880 | 16/60 | 0.73 | 122503 |
| budget 4000 | 3822 | 7/60 | 0.88 | 80528 |

At the default budget the survey turn adds half the tokens, and about half the time the model needs one
more call to find the definition in the saved file; counting that extra turn, input over the next 20
turns is 52% lower. Lower budgets save more but need the extra call more often. The case is one where
whole files are read; a model that greps first is not affected.

Tests: tests/test_tools_batch_budget.py, 11 tests. Full suite 528 OK; efficiency check no regressions.
Ablation full vs -tool_batch_budget: identical on bugfix, safety, stale (mid, strong; 18/18, 0.5433, 187)
and on fanout, longread, needle, catalog (weak, mid, strong; no cuts, same cost), because no simulated
turn passes 10,000 tokens of results.

## For the lead

- The default (10,000) only acts on real fan-out. With a 200k-token model it could be set from the
  context size (for example 5% of the window); that belongs with the context presets.
- An eval family where the model reads many files in one turn would show the trade-off in the main evals.
