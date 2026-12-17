# Delegated reading on benchreport

810 episodes, seeds 0..29, simulated model, 75s. W/L is per seed against `self` on the same preset. Cost counts the lead and its children. Lead input = the lead's own input tokens (uncached, cache reads and writes). Critical steps = lead steps plus the longest child per stage. "No context aids" turns off archive_cleared, notes_memory and episode_eviction.

| arm | profile | success | 95% CI | W/L | p | baseline ok | tuning ok | cost $ | $/solved | lead input | time s | critical steps | fallback |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| self | weak | 23/30 | 59%–88% | 0/0 | 1.000 | 97% | 77% | 0.346 | 0.451 | 426k | 115 | 40.5 | 0% |
| self | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 100% | 100% | 0.280 | 0.280 | 297k | 97 | 33.9 | 0% |
| self | strong | 29/30 | 83%–99% | 0/0 | 1.000 | 100% | 100% | 0.255 | 0.264 | 251k | 89 | 31.2 | 0% |
| values | weak | 10/30 | 19%–51% | 3/16 | 0.004 | 97% | 33% | 0.639 | 1.917 | 343k | 95 | 32.9 | 67% |
| values | mid | 29/30 | 83%–99% | 0/1 | 1.000 | 100% | 97% | 0.488 | 0.505 | 203k | 59 | 20.0 | 13% |
| values | strong | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.460 | 0.460 | 184k | 48 | 16.1 | 3% |
| files | weak | 10/30 | 19%–51% | 1/14 | 0.001 | 100% | 33% | 0.635 | 1.905 | 333k | 99 | 34.0 | 63% |
| files | mid | 26/30 | 70%–95% | 0/4 | 0.125 | 100% | 87% | 0.544 | 0.628 | 244k | 68 | 22.9 | 20% |
| files | strong | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.499 | 0.499 | 196k | 53 | 17.6 | 3% |
| sequential | weak | 11/30 | 22%–54% | 3/15 | 0.008 | 97% | 37% | 0.643 | 1.755 | 372k | 175 | 61.4 | 80% |
| sequential | mid | 27/30 | 74%–97% | 0/3 | 0.250 | 100% | 90% | 0.547 | 0.608 | 241k | 140 | 49.0 | 27% |
| sequential | strong | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.500 | 0.500 | 206k | 125 | 43.9 | 10% |
| files +child gate | weak | 15/30 | 33%–67% | 2/10 | 0.039 | 100% | 50% | 0.569 | 1.139 | 255k | 64 | 21.6 | 0% |
| files +child gate | mid | 28/30 | 79%–98% | 0/2 | 0.500 | 100% | 93% | 0.501 | 0.537 | 206k | 50 | 16.8 | 0% |
| files +child gate | strong | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.482 | 0.482 | 190k | 46 | 15.2 | 0% |
| sequential +child gate | weak | 16/30 | 36%–70% | 3/10 | 0.092 | 100% | 53% | 0.574 | 1.077 | 285k | 155 | 54.2 | 27% |
| sequential +child gate | mid | 29/30 | 83%–99% | 0/1 | 1.000 | 100% | 97% | 0.507 | 0.525 | 220k | 130 | 45.5 | 3% |
| sequential +child gate | strong | 30/30 | 89%–100% | 1/0 | 1.000 | 100% | 100% | 0.488 | 0.488 | 201k | 122 | 42.7 | 0% |
| self, no context aids | weak | 0/30 | 0%–11% | 0/0 | 1.000 | 0% | 0% | 0.588 | n/a | 971k | 163 | 58.3 | 0% |
| self, no context aids | mid | 0/30 | 0%–11% | 0/0 | 1.000 | 0% | 0% | 0.591 | n/a | 930k | 155 | 55.4 | 0% |
| self, no context aids | strong | 0/30 | 0%–11% | 0/0 | 1.000 | 0% | 0% | 0.591 | n/a | 913k | 150 | 53.9 | 0% |
| files, no context aids | weak | 8/30 | 14%–44% | 8/0 | 0.008 | 77% | 40% | 0.611 | 2.292 | 366k | 97 | 33.1 | 67% |
| files, no context aids | mid | 28/30 | 79%–98% | 28/0 | 0.000 | 97% | 93% | 0.528 | 0.566 | 258k | 65 | 22.0 | 23% |
| files, no context aids | strong | 30/30 | 89%–100% | 30/0 | 0.000 | 100% | 100% | 0.489 | 0.489 | 216k | 49 | 16.4 | 7% |
| files +child gate, no context aids | weak | 15/30 | 33%–67% | 15/0 | 0.000 | 93% | 57% | 0.547 | 1.094 | 278k | 60 | 20.2 | 10% |
| files +child gate, no context aids | mid | 30/30 | 89%–100% | 30/0 | 0.000 | 100% | 100% | 0.491 | 0.491 | 227k | 47 | 15.7 | 0% |
| files +child gate, no context aids | strong | 30/30 | 89%–100% | 30/0 | 0.000 | 100% | 100% | 0.473 | 0.473 | 210k | 43 | 14.1 | 0% |
