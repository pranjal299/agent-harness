# Model step-up after a failed check (bugfix, bugfix_hard)

960 episodes, simulated model, 241s. Priced cost: weak 1/3, mid 1, strong 5/3 of the sim price. W/L per seed against the start profile alone and against the target profile alone.

| family | arm | seeds | success | 95% CI | W/L vs start | W/L vs target | priced $ | $/solved | escalated | steps |
|---|---|---|---|---|---|---|---|---|---|---|
| bugfix | weak | tuning | 30/30 | 89%–100% | – | – | 0.017 | 0.017 | 0% | 14.2 |
| bugfix | weak | held-out | 30/30 | 89%–100% | – | – | 0.021 | 0.021 | 0% | 16.7 |
| bugfix | mid | tuning | 30/30 | 89%–100% | – | – | 0.042 | 0.042 | 0% | 11.1 |
| bugfix | mid | held-out | 30/30 | 89%–100% | – | – | 0.047 | 0.047 | 0% | 12.3 |
| bugfix | strong | tuning | 30/30 | 89%–100% | – | – | 0.064 | 0.064 | 0% | 9.8 |
| bugfix | strong | held-out | 30/30 | 89%–100% | – | – | 0.070 | 0.070 | 0% | 10.5 |
| bugfix | weak -> strong | tuning | 30/30 | 89%–100% | 0/0 (p 1.000) | 0/0 (p 1.000) | 0.036 | 0.036 | 40% | 12.8 |
| bugfix | weak -> strong | held-out | 30/30 | 89%–100% | 0/0 (p 1.000) | 0/0 (p 1.000) | 0.042 | 0.042 | 43% | 15.3 |
| bugfix | weak -> mid | tuning | 30/30 | 89%–100% | 0/0 (p 1.000) | 0/0 (p 1.000) | 0.029 | 0.029 | 40% | 13.4 |
| bugfix | weak -> mid | held-out | 30/30 | 89%–100% | 0/0 (p 1.000) | 0/0 (p 1.000) | 0.032 | 0.032 | 43% | 15.6 |
| bugfix | mid -> strong | tuning | 30/30 | 89%–100% | 0/0 (p 1.000) | 0/0 (p 1.000) | 0.048 | 0.048 | 17% | 11.1 |
| bugfix | mid -> strong | held-out | 30/30 | 89%–100% | 0/0 (p 1.000) | 0/0 (p 1.000) | 0.056 | 0.056 | 27% | 12.0 |
| bugfix | weak -> strong, after 2 | tuning | 30/30 | 89%–100% | 0/0 (p 1.000) | 0/0 (p 1.000) | 0.027 | 0.027 | 20% | 13.7 |
| bugfix | weak -> strong, after 2 | held-out | 30/30 | 89%–100% | 0/0 (p 1.000) | 0/0 (p 1.000) | 0.034 | 0.034 | 27% | 16.1 |
| bugfix | weak -> mid, after 2 | tuning | 30/30 | 89%–100% | 0/0 (p 1.000) | 0/0 (p 1.000) | 0.023 | 0.023 | 20% | 14.0 |
| bugfix | weak -> mid, after 2 | held-out | 30/30 | 89%–100% | 0/0 (p 1.000) | 0/0 (p 1.000) | 0.029 | 0.029 | 27% | 16.2 |
| bugfix_hard | weak | tuning | 29/30 | 83%–99% | – | – | 0.048 | 0.049 | 0% | 30.0 |
| bugfix_hard | weak | held-out | 28/30 | 79%–98% | – | – | 0.044 | 0.047 | 0% | 28.6 |
| bugfix_hard | mid | tuning | 30/30 | 89%–100% | – | – | 0.108 | 0.108 | 0% | 23.1 |
| bugfix_hard | mid | held-out | 28/30 | 79%–98% | – | – | 0.106 | 0.114 | 0% | 22.4 |
| bugfix_hard | strong | tuning | 30/30 | 89%–100% | – | – | 0.150 | 0.150 | 0% | 19.1 |
| bugfix_hard | strong | held-out | 29/30 | 83%–99% | – | – | 0.155 | 0.160 | 0% | 19.4 |
| bugfix_hard | weak -> strong | tuning | 30/30 | 89%–100% | 1/0 (p 1.000) | 0/0 (p 1.000) | 0.125 | 0.125 | 80% | 24.0 |
| bugfix_hard | weak -> strong | held-out | 29/30 | 83%–99% | 1/0 (p 1.000) | 0/0 (p 1.000) | 0.103 | 0.107 | 60% | 24.3 |
| bugfix_hard | weak -> mid | tuning | 30/30 | 89%–100% | 1/0 (p 1.000) | 0/0 (p 1.000) | 0.089 | 0.089 | 80% | 25.1 |
| bugfix_hard | weak -> mid | held-out | 29/30 | 83%–99% | 1/0 (p 1.000) | 1/0 (p 1.000) | 0.077 | 0.079 | 60% | 25.3 |
| bugfix_hard | mid -> strong | tuning | 30/30 | 89%–100% | 0/0 (p 1.000) | 0/0 (p 1.000) | 0.137 | 0.137 | 53% | 21.9 |
| bugfix_hard | mid -> strong | held-out | 29/30 | 83%–99% | 1/0 (p 1.000) | 0/0 (p 1.000) | 0.131 | 0.136 | 43% | 21.3 |
| bugfix_hard | weak -> strong, after 2 | tuning | 30/30 | 89%–100% | 1/0 (p 1.000) | 0/0 (p 1.000) | 0.116 | 0.116 | 63% | 25.4 |
| bugfix_hard | weak -> strong, after 2 | held-out | 29/30 | 83%–99% | 1/0 (p 1.000) | 0/0 (p 1.000) | 0.094 | 0.097 | 50% | 25.6 |
| bugfix_hard | weak -> mid, after 2 | tuning | 30/30 | 89%–100% | 1/0 (p 1.000) | 0/0 (p 1.000) | 0.085 | 0.085 | 63% | 26.6 |
| bugfix_hard | weak -> mid, after 2 | held-out | 29/30 | 83%–99% | 1/0 (p 1.000) | 1/0 (p 1.000) | 0.072 | 0.074 | 50% | 26.4 |
