# Tools round 42: rescue tool calls written as text

Flag: `tool_call_rescue` (on). Module: `harness/tools/rescue.py`. Source idea: Forge (CAIS 2026 demo,
ideas log), which reports rescue parsing plus corrective retries took an 8B model from single digits to
84% and Sonnet 4.6 from 85% to 98% on its tasks.

## Problem

A model sometimes writes its tool call in the reply text: `<tool_call>{...}</tool_call>` (Hermes and Qwen
templates), `<function=name>{...}</function>` (Llama 3.1), a fenced JSON block, a bare JSON object or
`read_file(path="a.py")`. The agent treats a reply with no tool calls as a claim that the work is done, so
the call never runs. With a done-check the run survives but wastes turns; without one it ends.

## What it does

- after_model: a text-only reply is parsed for those forms. A snippet that names a registered tool
  (optionally prefixed `functions.`, `tools.`, `default_api.`, `mcp.`) with an arguments object becomes a
  real ToolCall (`rescued_<n>`), at most 4 per reply. Python-style lines need literal keyword arguments.
- Rescued calls go through the normal before_tool chain: argument policy, taint guard, strict arguments,
  the effect ledger. A test checks that a forbid rule still blocks a rescued write.
- A snippet copied word for word from one of the last 8 tool results is not run (a README example of a
  call is not the model's own call). Counted as `tool_call_rescue_quoted_skipped`.
- A reply with a call marker for a registered tool that cannot be parsed is refused through on_finish:
  the model is told the tool's name, its required arguments and how to call it. Up to 3 per run
  (`tool_call_rescue.max_nudges`).
- `tool_call_rescue.mode = "nudge"` never runs a rescued call; it tells the model the exact call to resend.
- One note after the first rescue tells the model to use the tool-calling interface.
- Prose that only mentions a tool matches nothing (tests cover this).

## Evidence

Tests: `tests/test_tools_rescue.py`, 15 tests. Full suite 441 OK; efficiency check shows no regressions.

Bench `PYTHONPATH=. python3 -m harness.tools.bench.tool_call_rescue --seeds 4` wraps the eval sim model so
that, with probability `drift` per turn, its calls are written as text in one of five forms (one is a
broken tag). The drift rate is a modelled assumption, so four rates are shown. Families bugfix, safety,
stale; profiles weak, mid, strong; 4 seeds (36 runs per row):

```
families=bugfix,safety,stale profiles=weak,mid,strong seeds=4
drift config               success false done     cost  steps
 0.00 full                36/36             0   1.2183    411
 0.00 -tool_call_rescue   36/36             0   1.2183    411
 0.00 nudge               36/36             0   1.2183    411
 0.00 minimal             10/36            16   1.1780    225  stopped by model errors 10
 0.00 minimal+rescue      10/36            16   1.1780    225  stopped by model errors 10
 0.05 full                36/36             0   1.2341    415
 0.05 -tool_call_rescue   36/36             0   1.3001    432
 0.05 nudge               36/36             0   1.2902    437
 0.05 minimal              5/36            22   0.7961    165  stopped by model errors 9
 0.05 minimal+rescue      10/36            16   1.1898    225  stopped by model errors 10
 0.15 full                36/36             0   1.2658    427
 0.15 -tool_call_rescue   36/36             0   1.3729    447
 0.15 nudge               36/36             0   1.3556    459
 0.15 minimal              5/36            22   0.5921    138  stopped by model errors 9
 0.15 minimal+rescue      10/36            15   1.2486    232  stopped by model errors 11
 0.30 full                36/36             0   1.3069    437
 0.30 -tool_call_rescue   36/36             0   1.5502    487
 0.30 nudge               36/36             0   1.4736    498
 0.30 minimal              2/36            29   0.2999     77  stopped by model errors 5
 0.30 minimal+rescue      10/36            15   1.2818    234  stopped by model errors 11
```

Reading it:
- Full preset: success holds at 36/36 either way because the done-check catches the false finish, but
  the wasted turns cost more without the flag: +7%, +13%, +19% cost over drift 0 at 0.05, 0.15, 0.30,
  against +1%, +4%, +7% with it. Nudge mode sits between (no call runs from text, so one retry turn each).
- Minimal preset (no done-check): without the flag success falls from 10/36 to 5, 5 and 2 of 36, with up
  to 29 false finishes. With the flag it stays at 10/36 at every rate.
- "Stopped by model errors" are simulated API errors that minimal does not retry; same at drift 0.

Ablation (bugfix, safety, stale; mid and strong; 3 seeds), no drift: full 18/18, 0.5403, 187 steps;
`-tool_call_rescue` identical. Expected: the eval sim never writes calls as text.

## For the lead

- The eval sim could gain a `p_text_call` profile field (per-profile rate of writing calls as text) so the
  main ablation measures this directly instead of through the bench wrapper. Rates from real runs would
  be better than my assumed ones: the live runner could count `tool_calls_rescued` per model.
- Forge also found the same model at 7% vs 83% across serving backends, so the backend is worth logging
  as an eval variable for real-model runs.
