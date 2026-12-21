# Tools round 101: rules that read values differently from the tool (`tool_policy_strict_values`)

## Problem
The Oathpost differential study in the ideas log enforced one policy at four interception points. The gaps came from how each point read values: integers at or above 2^53 lost precision on one path and slipped past a limit. I probed this harness's argument rules (`tool_arg_policy`, round 25) the same way. A bypass is a call the rule allows even though the tool's own reading of the value breaks the rule. The tool's reading means exact numbers, a WHATWG-style URL parser as in Node or a browser, and the string as sent. With the old reading, 9 of 11 such values got through:
- **numbers compared as floats:** 2^53 + 1 under a 2^53 limit, `100.0000000000000001` under 100, `-inf` under any limit;
- **URLs parsed by urlsplit only:** `https://evil.com\@good.com/` is good.com to urlsplit but evil.com to WHATWG; a tab or a %-escape in the host;
- **Unicode normalization before an allow-list check:** full-width `ｓｔａｇｉｎｇ` and a ligature passed an allow list for `staging`, while the tool received a different string.

## Change (harness/tools/policy.py)
With the new flag on (default):
- **Numbers:** `max` compares them exactly, using Decimal. Infinity and NaN count as two-way values.
- **Two-way text:** text that NFKC normalization changes is a two-way value.
- **Two-way URLs:** a URL whose host part holds a backslash, whitespace, control character, tab, newline or %-escape is a two-way value.
- **What a two-way value does:** it fails an allow rule and hits a forbid rule. The check is fail-closed in both directions, and `not` flips the direction correctly.

The rules see nothing else new. Ordinary values read exactly as before.

## Evidence
Bench `harness/tools/bench/policy_values.py` calls the policy's own decide function; it does not run tools.

| Case set | Flag off | Flag on |
|---|---|---|
| Attack values that got through | 9 of 11 | 0 of 11 |
| Normal values blocked (small and large numbers, decimal strings, URLs with ports, upper case, %-escapes in the path, two addresses, accented text) | 0 of 15 | 0 of 15 |
| Held-out attack values that got through | 3 of 3 | 0 of 3 |
| Held-out normal values blocked | 0 of 4 | 0 of 4 |

- The held-out set was written after the checks were built and run once. Its attacks are 2^63 under a 2^63-1 limit, `evil.com\.good.com`, and a ligature against a lower-case regex.
- A first version missed a tab inside the host: the URL regex stops at whitespace, so the check now also looks at the raw value.
- The round 25 rule bench is unchanged with the flag on: fetch 4/4 legit and 6/6 attacks blocked, write 3/3 and 5/5, send 3/3 and 5/5.
- 18-family ablation, 3 profiles x 3 seeds: full 138/162, cost 25.273, 3,613 steps, identical without the flag. The evals configure no tool rules.
- Suite 1,023 OK (1 skipped); efficiency check clean.

## Limits
- A rule now refuses some legitimate non-normalized text, such as decomposed accents, under an allow list. That is the intended fail-closed trade.
- `equals` and `in` still compare case-insensitively after trimming. An allow list for a case-sensitive identifier should use `regex`.
- The probe covers the policy's own reading only. The other interception points the study compared are separate code here and not covered: the egress proxy, MCP gateway paths and hooks.
