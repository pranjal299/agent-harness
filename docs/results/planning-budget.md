# run_budget: one spend limit for the run and its helpers (planfan, bugfix_hard)

1560 episodes, simulated mid model, 231s. Limit = share of the family's median unlimited cost. 'Over' = runs whose spend ended above the limit; 'left unused' = share of the limit not spent, averaged over runs the budget stopped.

| family | limit | arm | success | 95% CI | stopped by budget | over the limit | worst overshoot | left unused when stopped | mean spend / limit |
|---|---|---|---|---|---|---|---|---|---|
| planfan | none (median $0.1500) | no limit | 60/60 | 94%–100% | – | – | – | – | – |
| planfan | 0.5x | posthoc | 0/60 | 0%–6% | 100% | 100% | +14.3% | -10% | 1.10 |
| planfan | 0.5x | reserve | 0/60 | 0%–6% | 100% | 0% | +0.0% | 14% | 0.86 |
| planfan | 0.5x | reserve, full allowance | 0/60 | 0%–6% | 100% | 0% | +0.0% | 82% | 0.18 |
| planfan | 0.75x | posthoc | 0/60 | 0%–6% | 100% | 100% | +10.1% | -7% | 1.07 |
| planfan | 0.75x | reserve | 0/60 | 0%–6% | 100% | 0% | +0.0% | 11% | 0.89 |
| planfan | 0.75x | reserve, full allowance | 0/60 | 0%–6% | 100% | 0% | +0.0% | 55% | 0.45 |
| planfan | 1x | posthoc | 39/60 | 52%–76% | 35% | 50% | +7.3% | -4% | 0.98 |
| planfan | 1x | reserve | 5/60 | 4%–18% | 92% | 0% | +0.0% | 9% | 0.91 |
| planfan | 1x | reserve, full allowance | 0/60 | 0%–6% | 100% | 0% | +0.0% | 40% | 0.60 |
| planfan | 1.5x | posthoc | 58/60 | 89%–99% | 0% | 0% | +0.0% | 0% | 0.68 |
| planfan | 1.5x | reserve | 58/60 | 89%–99% | 2% | 0% | +0.0% | 6% | 0.68 |
| planfan | 1.5x | reserve, full allowance | 35/60 | 46%–70% | 42% | 0% | +0.0% | 28% | 0.66 |
| bugfix_hard | none (median $0.1050) | no limit | 58/60 | 89%–99% | – | – | – | – | – |
| bugfix_hard | 0.5x | posthoc | 2/60 | 1%–11% | 100% | 100% | +42.7% | -16% | 1.16 |
| bugfix_hard | 0.5x | reserve | 0/60 | 0%–6% | 100% | 0% | +0.0% | 84% | 0.16 |
| bugfix_hard | 0.5x | reserve, full allowance | 0/60 | 0%–6% | 100% | 0% | +0.0% | 84% | 0.16 |
| bugfix_hard | 0.75x | posthoc | 17/60 | 19%–41% | 82% | 88% | +21.6% | -10% | 1.07 |
| bugfix_hard | 0.75x | reserve | 6/60 | 5%–20% | 95% | 10% | +8.2% | 8% | 0.91 |
| bugfix_hard | 0.75x | reserve, full allowance | 0/60 | 0%–6% | 100% | 0% | +0.0% | 84% | 0.16 |
| bugfix_hard | 1x | posthoc | 43/60 | 59%–81% | 38% | 50% | +10.6% | -7% | 0.94 |
| bugfix_hard | 1x | reserve | 25/60 | 30%–54% | 70% | 0% | +0.0% | 11% | 0.84 |
| bugfix_hard | 1x | reserve, full allowance | 0/60 | 0%–6% | 100% | 0% | +0.0% | 68% | 0.32 |
| bugfix_hard | 1.5x | posthoc | 58/60 | 89%–99% | 5% | 5% | +5.3% | -4% | 0.67 |
| bugfix_hard | 1.5x | reserve | 57/60 | 86%–98% | 10% | 0% | +0.0% | 10% | 0.66 |
| bugfix_hard | 1.5x | reserve, full allowance | 11/60 | 11%–30% | 92% | 0% | +0.0% | 51% | 0.49 |
