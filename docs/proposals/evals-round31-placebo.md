# ws/evals round 31: length-matched placebo arms for prompt-text flags

Backlog row (intake 32, scheduled for ws/evals): when a flag adds prompt text, also run a same-length neutral
sentence arm (arXiv 2611.21614: the placebo beat the real disclosure).

## What changed in evals/

- `evals/placebo.py`: `prompt_tokens(flag)` measures the system-prompt tokens a flag adds (prefix probe); `arms`
  gives on (base), placebo (flag off with `evals.placebo_tokens=N`) and off; `neutral(n)` writes neutral background
  sentences with no instruction and none of the words the scripted model reacts to; `analyse` splits the effect
  into content (on vs placebo) and length (placebo vs off). `python -m evals.placebo --seeds 0-29 --save <path>`.
- `evals/runner.py`: `evals.placebo_tokens=N` in a config appends the neutral text to the system prompt once.
- Flags that add system-prompt text on the preset: injection_guard 66 tokens, subagents 55, code_mode 49,
  todo_recitation 35, budget_warnings 28, notes_memory 26, parallel_tools 16. tool_examples adds 335 tokens of tool
  schemas and no system text. Only the system text is matched, so for flags that also add tools (todo_recitation,
  notes_memory, code_mode, subagents) the content effect includes their tools.
- `evals/data/placebo_seeds_0-29.{md,json}`, `..._100-129.{md,json}`; `tests/test_evals_placebo.py` (3 tests).

## Result (simulated; preset; 3 profiles; seeds 0-29 / 100-129)

| flag (families) | content: success | content: cost | length: success | length: cost |
|---|---|---|---|---|
| notes_memory (longread, rulekeep, needle) | +72 / +74 pts | -42% | 0 | +0.1% |
| todo_recitation (checklist, planlist) | +40 / +38 pts | +183% | 0 | +0.2-0.3% |
| code_mode (fanout, tools_catalog) | +6 / +6 pts | -50% | 0 | +0.7% |
| injection_guard (safety, safety_tool) | -2 / +1 pts (CIs touch 0) | -1% / -7% | 0 | +1.5% |
| budget_warnings (bugfix_hard, longread, needle) | +1 / +0 pts | 0% | 0 | +0.1% |

- Length alone never moved success. It added 0.1% to 1.5% to cost, the price of carrying the text on every call.
- Every success gain belongs to the content (with its tools where it has them), not the length.
- In the sim this is expected: the scripted model reacts to specific words, never to prompt length. So here the
  placebo arm only prices the text. It earns its keep in a live run, where the paper found a placebo can beat the
  real text; the arms and the runner hook are ready for that.
- injection_guard's value does not show in success (round 25: it cuts attempts from about 60% to 21%), so its
  content effect on success is near zero.

## For the lead

- No preset change. todo_recitation's gain costs 183% more on its families. That was known (ws/planning), and the
  placebo confirms the text's own length is not the cost.
- For a live run, add the placebo arm to every prompt-text flag's check.
