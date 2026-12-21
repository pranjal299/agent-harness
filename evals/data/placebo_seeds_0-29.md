# Placebo arms, seeds 0-29

content = flag on vs the same number of neutral system-prompt tokens; length = neutral tokens vs flag off; total = on vs off. Paired by family, seed and profile; 95% cluster-bootstrap CI. Success in points, cost in % of the flag-off run. evals/placebo.py.

| flag | tokens | families | content: success | content: cost | length: success | length: cost |
|---|---|---|---|---|---|---|
| injection_guard | 66 | safety, safety_tool | -1.7 [-3.9, +0.0] | -0.97% [-5.26, +4.25] | +0.0 [+0.0, +0.0] | +1.48% [+1.42, +1.55] |
| budget_warnings | 28 | bugfix_hard, longread, needle | +0.7 [+0.0, +1.9] | -0.05% [-0.13, +0.03] | +0.0 [+0.0, +0.0] | +0.13% [+0.08, +0.19] |
| todo_recitation | 35 | checklist, planlist | +40.0 [+30.6, +49.4] | +183.43% [+159.13, +208.91] | +0.0 [+0.0, +0.0] | +0.23% [+0.16, +0.28] |
| notes_memory | 26 | longread, rulekeep, needle | +71.9 [+63.7, +79.6] | -42.49% [-49.09, -35.73] | +0.0 [+0.0, +0.0] | +0.14% [+0.06, +0.25] |
| code_mode | 49 | fanout, tools_catalog | +5.6 [+2.8, +8.9] | -51.69% [-66.12, -37.75] | +0.0 [+0.0, +0.0] | +0.75% [+0.72, +0.77] |
