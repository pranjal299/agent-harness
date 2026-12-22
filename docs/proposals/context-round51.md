# Context round 51: do the clearing settings still pay with clear_keep_last 20?

Lead round 36 raised clear_keep_last from 4 to 20 (ws/evals sweep). My clearing settings were all measured at 4,
so each is left out of the new preset once. Fresh seeds 1900-1904, all 24 families, 3 profiles (360 pairs per
arm), plus ws/evals' registered skillproc family on seeds 1900-1914 (45 pairs per arm).

| left out of the preset | 24 families: W/L, cost | skillproc: W/L, cost |
|---|---|---|
| episode_eviction | 0/22, +40.9% | 0/0, +0.0% |
| cost_aware_clearing | 0/0, +1.5% | 0/1, +13.6% |
| context.evict_keep_reused | 0/0, +1.6% | 0/0, +0.0% |
| context.clear_trim_head | 0/0, +0.6% | 0/0, +0.0% |
| context.clear_skip_tools=load_skill | 0/0, +0.0% | 0/0, +0.1% |
| clear_keep_last back to 4 | 0/0, +0.0% | 0/19, -0.4% |

Preset: 322/360 solved, $0.1666 per solved task on the families; 20/45 on skillproc (its weak-profile failures
end done_wrong with the skill loaded, so they are not a clearing effect).

## Reading
- Nothing clashes with the larger keep window, and every clearing setting still saves cost or is neutral.
  Eviction still carries most of the value; the cost gate and the reuse rule each save about 1.5%.
- With 20 recent results kept whole, the load_skill exemption no longer changes either suite: ws/evals' skillproc
  finishes within that window. It still protects a skill on a task longer than 20 tool calls (my round 47 task
  needs about 30), so I suggest keeping it; it costs nothing.

No change proposed.
