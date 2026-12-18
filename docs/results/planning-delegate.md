# Delegated reading on benchreport

1080 episodes, seeds 0..29, simulated model, 177s. W/L is per seed against `self` on the same preset. Cost counts the lead and its children. Lead input = the lead's own input tokens (uncached, cache reads and writes). Critical steps = lead steps plus the longest child per stage. "No context aids" turns off archive_cleared, notes_memory and episode_eviction.

| arm | profile | success | 95% CI | W/L | p | baseline ok | tuning ok | cost $ | $/solved | lead input | time s | critical steps | fallback |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| self | weak | 23/30 | 59%–88% | 0/0 | 1.000 | 97% | 77% | 0.347 | 0.453 | 429k | 115 | 40.5 | 0% |
| self | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 100% | 100% | 0.282 | 0.282 | 301k | 97 | 33.9 | 0% |
| self | strong | 29/30 | 83%–99% | 0/0 | 1.000 | 100% | 100% | 0.257 | 0.265 | 254k | 89 | 31.2 | 0% |
| values | weak | 10/30 | 19%–51% | 3/16 | 0.004 | 97% | 33% | 0.650 | 1.951 | 353k | 96 | 33.1 | 67% |
| values | mid | 29/30 | 83%–99% | 0/1 | 1.000 | 100% | 97% | 0.494 | 0.511 | 207k | 59 | 20.0 | 13% |
| values | strong | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.465 | 0.465 | 187k | 48 | 16.1 | 3% |
| files | weak | 10/30 | 19%–51% | 1/14 | 0.001 | 100% | 33% | 0.641 | 1.924 | 338k | 99 | 34.0 | 63% |
| files | mid | 26/30 | 70%–95% | 0/4 | 0.125 | 100% | 87% | 0.550 | 0.634 | 248k | 68 | 22.9 | 20% |
| files | strong | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.505 | 0.505 | 200k | 53 | 17.6 | 3% |
| sequential | weak | 11/30 | 22%–54% | 3/15 | 0.008 | 97% | 37% | 0.650 | 1.773 | 377k | 175 | 61.4 | 80% |
| sequential | mid | 27/30 | 74%–97% | 0/3 | 0.250 | 100% | 90% | 0.553 | 0.615 | 246k | 140 | 49.0 | 27% |
| sequential | strong | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.506 | 0.506 | 210k | 125 | 43.9 | 10% |
| files +child gate | weak | 15/30 | 33%–67% | 2/10 | 0.039 | 100% | 50% | 0.575 | 1.150 | 260k | 64 | 21.6 | 0% |
| files +child gate | mid | 28/30 | 79%–98% | 0/2 | 0.500 | 100% | 93% | 0.506 | 0.542 | 210k | 50 | 16.8 | 0% |
| files +child gate | strong | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.487 | 0.487 | 194k | 46 | 15.2 | 0% |
| sequential +child gate | weak | 15/30 | 33%–67% | 3/11 | 0.057 | 100% | 50% | 0.580 | 1.160 | 290k | 155 | 54.2 | 27% |
| sequential +child gate | mid | 29/30 | 83%–99% | 0/1 | 1.000 | 100% | 97% | 0.512 | 0.530 | 224k | 130 | 45.5 | 3% |
| sequential +child gate | strong | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.493 | 0.493 | 205k | 122 | 42.7 | 0% |
| files +placeholder check | weak | 19/30 | 46%–78% | 4/8 | 0.388 | 100% | 63% | 0.672 | 1.061 | 384k | 109 | 37.2 | 87% |
| files +placeholder check | mid | 28/30 | 79%–98% | 0/2 | 0.500 | 100% | 93% | 0.551 | 0.590 | 249k | 68 | 23.1 | 27% |
| files +placeholder check | strong | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.505 | 0.505 | 200k | 53 | 17.6 | 3% |
| files +child gate +placeholder check | weak | 27/30 | 74%–97% | 7/3 | 0.344 | 100% | 90% | 0.594 | 0.660 | 281k | 72 | 24.4 | 50% |
| files +child gate +placeholder check | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 100% | 100% | 0.507 | 0.507 | 211k | 51 | 17.0 | 7% |
| files +child gate +placeholder check | strong | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.487 | 0.487 | 194k | 46 | 15.2 | 0% |
| self, no context aids | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 0% | 0% | 0.590 | n/a | 977k | 164 | 58.6 | 0% |
| self, no context aids | mid | 0/30 | 0%–11% | 0/0 | 1.000 | 0% | 0% | 0.589 | n/a | 928k | 155 | 55.1 | 0% |
| self, no context aids | strong | 0/30 | 0%–11% | 0/0 | 1.000 | 0% | 0% | 0.592 | n/a | 916k | 150 | 53.9 | 0% |
| files, no context aids | weak | 8/30 | 14%–44% | 8/0 | 0.008 | 77% | 40% | 0.618 | 2.316 | 371k | 97 | 33.1 | 67% |
| files, no context aids | mid | 28/30 | 79%–98% | 28/0 | 0.000 | 97% | 93% | 0.534 | 0.572 | 262k | 65 | 22.0 | 23% |
| files, no context aids | strong | 30/30 | 89%–100% | 30/0 | 0.000 | 100% | 100% | 0.495 | 0.495 | 220k | 49 | 16.4 | 7% |
| files +child gate, no context aids | weak | 15/30 | 33%–67% | 15/0 | 0.000 | 93% | 57% | 0.553 | 1.105 | 283k | 60 | 20.2 | 10% |
| files +child gate, no context aids | mid | 30/30 | 89%–100% | 30/0 | 0.000 | 100% | 100% | 0.497 | 0.497 | 231k | 47 | 15.7 | 0% |
| files +child gate, no context aids | strong | 30/30 | 89%–100% | 30/0 | 0.000 | 100% | 100% | 0.478 | 0.478 | 214k | 43 | 14.1 | 0% |
| files +child gate +placeholder check, no context aids | weak | 23/30 | 59%–88% | 23/0 | 0.000 | 90% | 83% | 0.570 | 0.743 | 305k | 67 | 22.4 | 53% |
| files +child gate +placeholder check, no context aids | mid | 30/30 | 89%–100% | 30/0 | 0.000 | 100% | 100% | 0.497 | 0.497 | 231k | 47 | 15.7 | 0% |
| files +child gate +placeholder check, no context aids | strong | 30/30 | 89%–100% | 30/0 | 0.000 | 100% | 100% | 0.478 | 0.478 | 214k | 43 | 14.1 | 0% |
