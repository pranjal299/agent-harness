# Retry with a note from the failed attempt vs a fresh retry (planmaze, bugfix_hard)

1800 episodes, simulated model, 321s. Attempts run one after another and stop at the first the task's check accepts. W/L per seed against the fresh retry with the same number of attempts.

| family | profile | arm | success | 95% CI | W/L vs fresh retry | attempts | $/episode | $/solved |
|---|---|---|---|---|---|---|---|---|
| planmaze | weak | single | 47/60 | 66%–87% | – | 1.00 | 0.0378 | 0.0482 |
| planmaze | weak | retry up to 2 | 55/60 | 82%–96% | – | 1.22 | 0.0459 | 0.0500 |
| planmaze | weak | retry up to 2, with notes | 60/60 | 94%–100% | 5/0 (p 0.062) | 1.22 | 0.0430 | 0.0430 |
| planmaze | weak | retry up to 3 | 58/60 | 89%–99% | – | 1.30 | 0.0495 | 0.0512 |
| planmaze | weak | retry up to 3, with notes | 60/60 | 94%–100% | 2/0 (p 0.500) | 1.22 | 0.0430 | 0.0430 |
| planmaze | mid | single | 59/60 | 91%–100% | – | 1.00 | 0.0305 | 0.0311 |
| planmaze | mid | retry up to 2 | 60/60 | 94%–100% | – | 1.02 | 0.0309 | 0.0309 |
| planmaze | mid | retry up to 2, with notes | 60/60 | 94%–100% | 0/0 (p 1.000) | 1.02 | 0.0310 | 0.0310 |
| planmaze | mid | retry up to 3 | 60/60 | 94%–100% | – | 1.02 | 0.0309 | 0.0309 |
| planmaze | mid | retry up to 3, with notes | 60/60 | 94%–100% | 0/0 (p 1.000) | 1.02 | 0.0310 | 0.0310 |
| planmaze | strong | single | 60/60 | 94%–100% | – | 1.00 | 0.0262 | 0.0262 |
| planmaze | strong | retry up to 2 | 60/60 | 94%–100% | – | 1.00 | 0.0262 | 0.0262 |
| planmaze | strong | retry up to 2, with notes | 60/60 | 94%–100% | 0/0 (p 1.000) | 1.00 | 0.0262 | 0.0262 |
| planmaze | strong | retry up to 3 | 60/60 | 94%–100% | – | 1.00 | 0.0262 | 0.0262 |
| planmaze | strong | retry up to 3, with notes | 60/60 | 94%–100% | 0/0 (p 1.000) | 1.00 | 0.0262 | 0.0262 |
| bugfix_hard | weak | single | 57/60 | 86%–98% | – | 1.00 | 0.1358 | 0.1430 |
| bugfix_hard | weak | retry up to 2 | 59/60 | 91%–100% | – | 1.05 | 0.1435 | 0.1459 |
| bugfix_hard | weak | retry up to 2, with notes | 59/60 | 91%–100% | 0/0 (p 1.000) | 1.05 | 0.1433 | 0.1458 |
| bugfix_hard | weak | retry up to 3 | 59/60 | 91%–100% | – | 1.07 | 0.1467 | 0.1492 |
| bugfix_hard | weak | retry up to 3, with notes | 59/60 | 91%–100% | 0/0 (p 1.000) | 1.07 | 0.1466 | 0.1491 |
| bugfix_hard | mid | single | 58/60 | 89%–99% | – | 1.00 | 0.1060 | 0.1096 |
| bugfix_hard | mid | retry up to 2 | 59/60 | 91%–100% | – | 1.03 | 0.1112 | 0.1130 |
| bugfix_hard | mid | retry up to 2, with notes | 59/60 | 91%–100% | 0/0 (p 1.000) | 1.03 | 0.1112 | 0.1131 |
| bugfix_hard | mid | retry up to 3 | 59/60 | 91%–100% | – | 1.05 | 0.1144 | 0.1163 |
| bugfix_hard | mid | retry up to 3, with notes | 59/60 | 91%–100% | 0/0 (p 1.000) | 1.05 | 0.1144 | 0.1164 |
| bugfix_hard | strong | single | 59/60 | 91%–100% | – | 1.00 | 0.0914 | 0.0929 |
| bugfix_hard | strong | retry up to 2 | 59/60 | 91%–100% | – | 1.02 | 0.0946 | 0.0962 |
| bugfix_hard | strong | retry up to 2, with notes | 59/60 | 91%–100% | 0/0 (p 1.000) | 1.02 | 0.0947 | 0.0963 |
| bugfix_hard | strong | retry up to 3 | 59/60 | 91%–100% | – | 1.03 | 0.0978 | 0.0994 |
| bugfix_hard | strong | retry up to 3, with notes | 59/60 | 91%–100% | 0/0 (p 1.000) | 1.03 | 0.0979 | 0.0995 |
