# Placebo arms, seeds 100-129

content = flag on vs the same number of neutral system-prompt tokens; length = neutral tokens vs flag off; total = on vs off. Paired by family, seed and profile; 95% cluster-bootstrap CI. Success in points, cost in % of the flag-off run. evals/placebo.py.

| flag | tokens | families | content: success | content: cost | length: success | length: cost |
|---|---|---|---|---|---|---|
| injection_guard | 66 | safety, safety_tool | +0.6 [+0.0, +1.7] | -7.31% [-10.98, -4.23] | +0.0 [+0.0, +0.0] | +1.53% [+1.49, +1.58] |
| budget_warnings | 28 | bugfix_hard, longread, needle | +0.4 [+0.0, +1.1] | -0.14% [-0.28, -0.02] | +0.0 [+0.0, +0.0] | +0.06% [-0.04, +0.15] |
| todo_recitation | 35 | checklist, planlist | +37.8 [+29.4, +46.7] | +182.59% [+158.35, +208.66] | +0.0 [+0.0, +0.0] | +0.32% [+0.17, +0.50] |
| notes_memory | 26 | longread, rulekeep, needle | +74.1 [+66.3, +81.5] | -42.03% [-48.70, -34.75] | +0.0 [+0.0, +0.0] | +0.13% [+0.07, +0.21] |
| code_mode | 49 | fanout, tools_catalog | +5.6 [+2.8, +8.9] | -49.85% [-63.74, -35.87] | +0.0 [+0.0, +0.0] | +0.74% [+0.71, +0.76] |
