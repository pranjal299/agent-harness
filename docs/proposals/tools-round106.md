# Tools round 106: withhold mode for result_consistency_check

Picked from the lead's intake 33 list for ws/tools ("a withhold mode for result_consistency_check").

## What it does
`result_consistency_check.mode` is `note` (default, unchanged) or `withhold`. In withhold mode, for a
read-only tool, a result that is broken in a hard way (not valid JSON or cut off, not what was asked for,
or a count that does not match its list) is not shown as data:

- the identical call is made once more;
- if the second answer passes, the model sees it, with one line saying the first answer was broken;
- if it is broken again, the call returns a tool error naming the problem, and the broken text is not shown.
  The error quotes no server text (the cut-off tail and quoted values are dropped), since it sits outside the
  untrusted-data wrapper.

Soft signals (a field missing, renamed or changing type) stay notes, since a strange result can still be right.
Tools that are not read-only always get the note: a second call could repeat an effect, and an error would hide
that the call ran. Stats: `consistency_retries`, `consistency_withheld`.

## Evals (harness/tools/bench/result_consistency.py: run_withhold, run_withhold_held)
Each of the 9 fault kinds is served once (passing fault, the second call is fine) and twice (lasting fault).

| set | mode | broken shown as data | recovered | withheld | extra calls |
|---|---|---|---|---|---|
| main (18) | note | 18 | 0 | 0 | 0 |
| main (18) | withhold | 6 (the soft field faults, with notes) | 6 | 6 | 12 |
| held-out r97+r104 (18) | note | 18 | 0 | 0 | 0 |
| held-out r97+r104 (18) | withhold | 2 (soft) | 8 | 8 | 16 |

Benign results (15 main, 16 held-out): 0 changed, 0 extra calls, in both modes. Tools marked not read-only:
0 second calls. The held-out numbers come from a run after one bench fix: the first held-out run used fixed
"good" replies that did not match the call's own arguments, so recoveries were counted as withheld; the
replies are now built from the call. Mode itself was not tuned on the held-out sets.

Suite 1043 OK (1 skipped), efficiency clean, 18-family ablation full vs -result_consistency_check 138/162 both,
cost 25.273, 3613 steps (no MCP tools in those families).

## Limits
- An untrusted configured server's readOnlyHint is cleared by mcp_annotations_need_trust, so its tools get notes
  only. I kept it that way: a claimed read-only tool could still do something on a second call.
- One second try only; a fault that clears after a delay is still withheld.
- Default stays `note`. Suggest the lead turn on `withhold` in recommended presets only after a real-model check,
  since a withheld result turns into an error the model has to route around.

## Related evidence found after building (ideas log part 3)
SilentGuard (Virginia Tech/Genentech, arXiv 2611.20595) does the same thing: exact invariant checks on API
results, one re-check, withhold on exact failure, warn on learned checks. Across 7 open models under injected
faults, wrong answers fell from 74.0% to 1.7%, while a warning alone gave 70.1% and clean accuracy stayed
unchanged. That is a synthetic benchmark, but it supports withholding over noting for exact checks.
