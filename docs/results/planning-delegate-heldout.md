# Delegated reading on benchreport

1080 episodes, seeds 100..129, simulated model, 171s. W/L is per seed against `self` on the same preset. Cost counts the lead and its children. Lead input = the lead's own input tokens (uncached, cache reads and writes). Critical steps = lead steps plus the longest child per stage. "No context aids" turns off archive_cleared, notes_memory and episode_eviction.

| arm | profile | success | 95% CI | W/L | p | baseline ok | tuning ok | cost $ | $/solved | lead input | time s | critical steps | fallback |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| self | weak | 19/30 | 46%–78% | 0/0 | 1.000 | 93% | 67% | 0.350 | 0.553 | 430k | 116 | 40.9 | 0% |
| self | mid | 29/30 | 83%–99% | 0/0 | 1.000 | 97% | 100% | 0.278 | 0.288 | 293k | 96 | 33.4 | 0% |
| self | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 100% | 100% | 0.255 | 0.255 | 250k | 89 | 31.1 | 0% |
| values | weak | 4/30 | 5%–30% | 1/16 | 0.000 | 100% | 13% | 0.618 | 4.635 | 410k | 98 | 34.0 | 83% |
| values | mid | 27/30 | 74%–97% | 1/3 | 0.625 | 100% | 90% | 0.492 | 0.546 | 211k | 60 | 20.2 | 13% |
| values | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 100% | 100% | 0.463 | 0.463 | 185k | 49 | 16.3 | 0% |
| files | weak | 11/30 | 22%–54% | 4/12 | 0.077 | 100% | 37% | 0.642 | 1.751 | 411k | 103 | 35.5 | 70% |
| files | mid | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.561 | 0.561 | 236k | 68 | 22.9 | 17% |
| files | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 100% | 100% | 0.506 | 0.506 | 200k | 53 | 17.7 | 3% |
| sequential | weak | 11/30 | 22%–54% | 5/13 | 0.096 | 100% | 37% | 0.646 | 1.762 | 352k | 173 | 60.6 | 67% |
| sequential | mid | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.562 | 0.562 | 246k | 143 | 49.9 | 23% |
| sequential | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 100% | 100% | 0.516 | 0.516 | 211k | 126 | 44.3 | 0% |
| files +child gate | weak | 10/30 | 19%–51% | 4/13 | 0.049 | 100% | 33% | 0.562 | 1.686 | 293k | 66 | 22.4 | 7% |
| files +child gate | mid | 29/30 | 83%–99% | 1/1 | 1.000 | 100% | 97% | 0.504 | 0.522 | 210k | 50 | 16.7 | 0% |
| files +child gate | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 100% | 100% | 0.486 | 0.486 | 193k | 45 | 15.0 | 0% |
| sequential +child gate | weak | 9/30 | 17%–48% | 3/13 | 0.021 | 100% | 30% | 0.576 | 1.921 | 282k | 150 | 52.7 | 13% |
| sequential +child gate | mid | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.510 | 0.510 | 223k | 129 | 45.3 | 3% |
| sequential +child gate | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 100% | 100% | 0.492 | 0.492 | 204k | 121 | 42.5 | 0% |
| files +placeholder check | weak | 18/30 | 42%–75% | 5/6 | 1.000 | 100% | 60% | 0.649 | 1.082 | 421k | 107 | 36.6 | 80% |
| files +placeholder check | mid | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.561 | 0.561 | 236k | 68 | 22.9 | 17% |
| files +placeholder check | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 100% | 100% | 0.506 | 0.506 | 200k | 53 | 17.7 | 3% |
| files +child gate +placeholder check | weak | 24/30 | 63%–90% | 8/3 | 0.227 | 100% | 80% | 0.577 | 0.722 | 311k | 73 | 24.8 | 67% |
| files +child gate +placeholder check | mid | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.505 | 0.505 | 210k | 50 | 16.8 | 3% |
| files +child gate +placeholder check | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 100% | 100% | 0.486 | 0.486 | 193k | 45 | 15.0 | 0% |
| self, no context aids | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 0% | 0% | 0.586 | n/a | 961k | 162 | 57.8 | 0% |
| self, no context aids | mid | 0/30 | 0%–11% | 0/0 | 1.000 | 0% | 0% | 0.588 | n/a | 929k | 154 | 54.9 | 0% |
| self, no context aids | strong | 0/30 | 0%–11% | 0/0 | 1.000 | 0% | 0% | 0.591 | n/a | 912k | 150 | 53.6 | 0% |
| files, no context aids | weak | 10/30 | 19%–51% | 10/0 | 0.002 | 83% | 33% | 0.645 | 1.935 | 428k | 103 | 35.1 | 77% |
| files, no context aids | mid | 30/30 | 89%–100% | 30/0 | 0.000 | 100% | 100% | 0.538 | 0.538 | 249k | 63 | 21.2 | 20% |
| files, no context aids | strong | 30/30 | 89%–100% | 30/0 | 0.000 | 100% | 100% | 0.491 | 0.491 | 216k | 50 | 16.6 | 0% |
| files +child gate, no context aids | weak | 12/30 | 25%–58% | 12/0 | 0.000 | 100% | 40% | 0.547 | 1.367 | 276k | 57 | 19.2 | 0% |
| files +child gate, no context aids | mid | 30/30 | 89%–100% | 30/0 | 0.000 | 100% | 100% | 0.493 | 0.493 | 228k | 47 | 15.7 | 0% |
| files +child gate, no context aids | strong | 30/30 | 89%–100% | 30/0 | 0.000 | 100% | 100% | 0.476 | 0.476 | 212k | 43 | 14.0 | 0% |
| files +child gate +placeholder check, no context aids | weak | 26/30 | 70%–95% | 26/0 | 0.000 | 97% | 90% | 0.573 | 0.662 | 306k | 67 | 22.4 | 60% |
| files +child gate +placeholder check, no context aids | mid | 30/30 | 89%–100% | 30/0 | 0.000 | 100% | 100% | 0.493 | 0.493 | 228k | 47 | 15.7 | 0% |
| files +child gate +placeholder check, no context aids | strong | 30/30 | 89%–100% | 30/0 | 0.000 | 100% | 100% | 0.476 | 0.476 | 212k | 43 | 14.0 | 0% |
