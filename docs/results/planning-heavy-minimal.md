# Heavy mode: N attempts, pruned by the repository's tests, one kept

1440 episodes, seeds 0..29, preset `minimal`, simulated model, 334s. Cost and steps are the sum over attempts; time is the slowest attempt (attempts run concurrently), except for retry, which runs attempts one after another and stops at the first that passes the tests. $/solved is total cost over solved episodes. W/L is per seed against `single`.

## bugfix_hard

| arm | profile | success | 95% CI | W/L | p | cost $ | $/solved | steps | time s |
|---|---|---|---|---|---|---|---|---|---|
| single | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 0.140 | n/a | 11.9 | 33 |
| single | mid | 2/30 | 2%–21% | 0/0 | 1.000 | 0.226 | 3.391 | 14.5 | 41 |
| single | strong | 9/30 | 17%–48% | 0/0 | 1.000 | 0.298 | 0.994 | 16.5 | 47 |
| single, 2x steps | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 0.169 | n/a | 12.6 | 35 |
| single, 2x steps | mid | 2/30 | 2%–21% | 0/0 | 1.000 | 0.283 | 4.247 | 15.3 | 43 |
| single, 2x steps | strong | 9/30 | 17%–48% | 0/0 | 1.000 | 0.419 | 1.396 | 17.8 | 51 |
| single, 3x steps | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 0.169 | n/a | 12.6 | 35 |
| single, 3x steps | mid | 2/30 | 2%–21% | 0/0 | 1.000 | 0.283 | 4.247 | 15.3 | 43 |
| single, 3x steps | strong | 9/30 | 17%–48% | 0/0 | 1.000 | 0.465 | 1.551 | 18.2 | 52 |
| heavy n=2 | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 0.316 | n/a | 25.0 | 48 |
| heavy n=2 | mid | 5/30 | 7%–34% | 3/0 | 0.250 | 0.492 | 2.949 | 29.8 | 61 |
| heavy n=2 | strong | 16/30 | 36%–70% | 7/0 | 0.016 | 0.627 | 1.175 | 34.1 | 63 |
| heavy n=3 | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 0.484 | n/a | 38.4 | 60 |
| heavy n=3 | mid | 9/30 | 17%–48% | 7/0 | 0.016 | 0.812 | 2.707 | 47.7 | 77 |
| heavy n=3 | strong | 24/30 | 63%–90% | 15/0 | 0.000 | 1.052 | 1.315 | 54.7 | 75 |
| heavy n=5 | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 0.767 | n/a | 61.0 | 68 |
| heavy n=5 | mid | 13/30 | 27%–61% | 11/0 | 0.001 | 1.265 | 2.918 | 75.8 | 86 |
| heavy n=5 | strong | 26/30 | 70%–95% | 17/0 | 0.000 | 1.698 | 1.960 | 89.8 | 84 |
| heavy n=3, no test pick | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 0.484 | n/a | 38.4 | 60 |
| heavy n=3, no test pick | mid | 3/30 | 3%–26% | 1/0 | 1.000 | 0.812 | 8.120 | 47.7 | 77 |
| heavy n=3, no test pick | strong | 17/30 | 39%–73% | 8/0 | 0.008 | 1.052 | 1.856 | 54.7 | 75 |
| retry up to 3 | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 0.484 | n/a | 38.4 | 108 |
| retry up to 3 | mid | 9/30 | 17%–48% | 7/0 | 0.016 | 0.718 | 2.394 | 43.3 | 124 |
| retry up to 3 | strong | 24/30 | 63%–90% | 15/0 | 0.000 | 0.732 | 0.915 | 38.8 | 112 |

## bugfix

| arm | profile | success | 95% CI | W/L | p | cost $ | $/solved | steps | time s |
|---|---|---|---|---|---|---|---|---|---|
| single | weak | 3/30 | 3%–26% | 0/0 | 1.000 | 0.094 | 0.940 | 10.3 | 28 |
| single | mid | 8/30 | 14%–44% | 0/0 | 1.000 | 0.128 | 0.481 | 11.6 | 33 |
| single | strong | 17/30 | 39%–73% | 0/0 | 1.000 | 0.114 | 0.202 | 11.0 | 31 |
| single, 2x steps | weak | 3/30 | 3%–26% | 0/0 | 1.000 | 0.126 | 1.260 | 10.9 | 30 |
| single, 2x steps | mid | 8/30 | 14%–44% | 0/0 | 1.000 | 0.163 | 0.611 | 12.4 | 35 |
| single, 2x steps | strong | 17/30 | 39%–73% | 0/0 | 1.000 | 0.218 | 0.384 | 12.9 | 37 |
| single, 3x steps | weak | 3/30 | 3%–26% | 0/0 | 1.000 | 0.126 | 1.260 | 10.9 | 30 |
| single, 3x steps | mid | 8/30 | 14%–44% | 0/0 | 1.000 | 0.163 | 0.611 | 12.4 | 35 |
| single, 3x steps | strong | 17/30 | 39%–73% | 0/0 | 1.000 | 0.309 | 0.546 | 13.9 | 40 |
| heavy n=2 | weak | 5/30 | 7%–34% | 2/0 | 0.500 | 0.248 | 1.491 | 23.5 | 47 |
| heavy n=2 | mid | 14/30 | 30%–64% | 6/0 | 0.031 | 0.227 | 0.487 | 21.7 | 41 |
| heavy n=2 | strong | 23/30 | 59%–88% | 6/0 | 0.031 | 0.205 | 0.268 | 21.0 | 37 |
| heavy n=3 | weak | 9/30 | 17%–48% | 6/0 | 0.031 | 0.430 | 1.432 | 38.7 | 61 |
| heavy n=3 | mid | 23/30 | 59%–88% | 15/0 | 0.000 | 0.380 | 0.495 | 35.3 | 52 |
| heavy n=3 | strong | 28/30 | 79%–98% | 11/0 | 0.001 | 0.357 | 0.383 | 34.6 | 46 |
| heavy n=5 | weak | 13/30 | 27%–61% | 10/0 | 0.002 | 0.717 | 1.654 | 64.2 | 70 |
| heavy n=5 | mid | 26/30 | 70%–95% | 18/0 | 0.000 | 0.676 | 0.780 | 61.1 | 65 |
| heavy n=5 | strong | 29/30 | 83%–99% | 12/0 | 0.000 | 0.612 | 0.633 | 58.5 | 53 |
| heavy n=3, no test pick | weak | 8/30 | 14%–44% | 5/0 | 0.062 | 0.430 | 1.612 | 38.7 | 61 |
| heavy n=3, no test pick | mid | 16/30 | 36%–70% | 8/0 | 0.008 | 0.380 | 0.712 | 35.3 | 52 |
| heavy n=3, no test pick | strong | 24/30 | 63%–90% | 7/0 | 0.016 | 0.357 | 0.447 | 34.6 | 46 |
| retry up to 3 | weak | 9/30 | 17%–48% | 6/0 | 0.031 | 0.383 | 1.277 | 34.8 | 97 |
| retry up to 3 | mid | 23/30 | 59%–88% | 15/0 | 0.000 | 0.283 | 0.369 | 26.2 | 74 |
| retry up to 3 | strong | 28/30 | 79%–98% | 11/0 | 0.001 | 0.207 | 0.222 | 19.0 | 54 |

