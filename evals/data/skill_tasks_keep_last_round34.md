# Both skill tasks, clear_keep_last 4 vs 20, today's preset (main round 35: load_skill kept, evict_keep_reused on)

Simulated, weak/mid/strong, 30 seeds each, paired by seed and profile, 95% cluster bootstrap.

| family | seeds | preset success | keep 20 success | paired change | cost a run, preset to keep 20 |
|---|---|---|---|---|---|
| skillproc (ws/context) | 0-29 | 85/90 | 85/90 | +0.0 [+0.0, +0.0] | $0.333 to $0.395 |
| skillproc (ws/context) | 1800-1829 | 87/90 | 87/90 | +0.0 [+0.0, +0.0] | $0.332 to $0.396 |
| skillrelease (evals) | 0-29 | 3/90 | 45/90 | +46.7 [+37.8, +54.4] | $0.259 to $0.258 |
| skillrelease (evals) | 1800-1829 | 5/90 | 39/90 | +37.8 [+30.0, +45.6] | $0.260 to $0.258 |
