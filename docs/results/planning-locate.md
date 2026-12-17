# Bounded parallel retrieval (`parallel_locate`) on bugfix_hard

360 episodes, seeds 0..29, preset `recommended`, simulated model, 100s. Time is the simulated wall clock (model latency plus tool latency). W/L is per seed against `sequential`. The arms change model behaviour as well as tools (see the module docstring).

| arm | profile | success | 95% CI | W/L | p | cost $ | $/solved | steps | input tok | time s | locate calls |
|---|---|---|---|---|---|---|---|---|---|---|---|
| sequential | weak | 29/30 | 83%–99% | 0/0 | 1.000 | 0.144 | 0.149 | 31.6 | 209676 | 89 | 0.0 |
| sequential | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.106 | 0.106 | 23.9 | 137437 | 68 | 0.0 |
| sequential | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.088 | 0.088 | 19.6 | 105995 | 57 | 0.0 |
| parallel calls | weak | 29/30 | 83%–99% | 1/1 | 1.000 | 0.101 | 0.105 | 26.0 | 145731 | 75 | 0.0 |
| parallel calls | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.070 | 0.070 | 18.1 | 86889 | 53 | 0.0 |
| parallel calls | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.056 | 0.056 | 14.4 | 62990 | 43 | 0.0 |
| locate | weak | 30/30 | 89%–100% | 1/0 | 1.000 | 0.084 | 0.084 | 23.8 | 111849 | 69 | 1.0 |
| locate | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.057 | 0.057 | 16.7 | 66058 | 49 | 1.0 |
| locate | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.046 | 0.046 | 13.5 | 48303 | 40 | 1.0 |
| locate tool, unused | weak | 29/30 | 83%–99% | 0/0 | 1.000 | 0.146 | 0.151 | 31.6 | 213512 | 89 | 0.0 |
| locate tool, unused | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.107 | 0.107 | 23.9 | 140371 | 68 | 0.0 |
| locate tool, unused | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.089 | 0.089 | 19.6 | 108286 | 57 | 0.0 |
