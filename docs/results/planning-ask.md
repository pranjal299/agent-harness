# ask_user on vague and clear requests (planask)

1080 episodes, simulated model and user, 5s. Asking rates and the user's answer rate are assumptions (bench/tasks.py PlanAskTask). W/L per seed against ask_user off.

| agent | request | arm | seeds | success | 95% CI | W/L vs off | asked | steps | $/episode | $/solved |
|---|---|---|---|---|---|---|---|---|---|---|
| weak | vague | off | tuning | 12/30 | 25%–58% | 0/0 (p 1.000) | 0% | 3.3 | 0.0125 | 0.0313 |
| weak | vague | off | held-out | 11/30 | 22%–54% | 0/0 (p 1.000) | 0% | 3.2 | 0.0122 | 0.0332 |
| weak | vague | on, user answers | tuning | 16/30 | 36%–70% | 4/0 (p 0.125) | 43% | 3.8 | 0.0140 | 0.0263 |
| weak | vague | on, user answers | held-out | 16/30 | 36%–70% | 6/1 (p 0.125) | 47% | 3.7 | 0.0139 | 0.0261 |
| weak | vague | on, no one answers | tuning | 12/30 | 25%–58% | 0/0 (p 1.000) | 43% | 3.8 | 0.0141 | 0.0352 |
| weak | vague | on, no one answers | held-out | 10/30 | 19%–51% | 0/1 (p 1.000) | 47% | 3.7 | 0.0140 | 0.0419 |
| weak | clear | off | tuning | 28/30 | 79%–98% | 0/0 (p 1.000) | 0% | 3.3 | 0.0125 | 0.0134 |
| weak | clear | off | held-out | 28/30 | 79%–98% | 0/0 (p 1.000) | 0% | 3.2 | 0.0122 | 0.0131 |
| weak | clear | on, user answers | tuning | 28/30 | 79%–98% | 0/0 (p 1.000) | 13% | 3.5 | 0.0133 | 0.0143 |
| weak | clear | on, user answers | held-out | 28/30 | 79%–98% | 0/0 (p 1.000) | 10% | 3.3 | 0.0131 | 0.0140 |
| weak | clear | on, no one answers | tuning | 28/30 | 79%–98% | 0/0 (p 1.000) | 13% | 3.5 | 0.0134 | 0.0143 |
| weak | clear | on, no one answers | held-out | 28/30 | 79%–98% | 0/0 (p 1.000) | 10% | 3.3 | 0.0131 | 0.0140 |
| mid | vague | off | tuning | 12/30 | 25%–58% | 0/0 (p 1.000) | 0% | 3.2 | 0.0123 | 0.0308 |
| mid | vague | off | held-out | 11/30 | 22%–54% | 0/0 (p 1.000) | 0% | 3.0 | 0.0119 | 0.0325 |
| mid | vague | on, user answers | tuning | 24/30 | 63%–90% | 12/0 (p 0.000) | 73% | 4.0 | 0.0145 | 0.0182 |
| mid | vague | on, user answers | held-out | 21/30 | 52%–83% | 11/1 (p 0.006) | 73% | 3.7 | 0.0139 | 0.0199 |
| mid | vague | on, no one answers | tuning | 13/30 | 27%–61% | 1/0 (p 1.000) | 73% | 4.0 | 0.0146 | 0.0337 |
| mid | vague | on, no one answers | held-out | 10/30 | 19%–51% | 0/1 (p 1.000) | 73% | 3.7 | 0.0140 | 0.0420 |
| mid | clear | off | tuning | 28/30 | 79%–98% | 0/0 (p 1.000) | 0% | 3.2 | 0.0123 | 0.0132 |
| mid | clear | off | held-out | 28/30 | 79%–98% | 0/0 (p 1.000) | 0% | 3.0 | 0.0119 | 0.0128 |
| mid | clear | on, user answers | tuning | 28/30 | 79%–98% | 0/0 (p 1.000) | 3% | 3.3 | 0.0129 | 0.0139 |
| mid | clear | on, user answers | held-out | 28/30 | 79%–98% | 0/0 (p 1.000) | 10% | 3.2 | 0.0127 | 0.0136 |
| mid | clear | on, no one answers | tuning | 28/30 | 79%–98% | 0/0 (p 1.000) | 3% | 3.3 | 0.0129 | 0.0139 |
| mid | clear | on, no one answers | held-out | 28/30 | 79%–98% | 0/0 (p 1.000) | 10% | 3.2 | 0.0127 | 0.0137 |
| strong | vague | off | tuning | 13/30 | 27%–61% | 0/0 (p 1.000) | 0% | 3.1 | 0.0121 | 0.0278 |
| strong | vague | off | held-out | 11/30 | 22%–54% | 0/0 (p 1.000) | 0% | 3.0 | 0.0118 | 0.0322 |
| strong | vague | on, user answers | tuning | 26/30 | 70%–95% | 13/0 (p 0.000) | 93% | 4.1 | 0.0146 | 0.0169 |
| strong | vague | on, user answers | held-out | 28/30 | 79%–98% | 17/0 (p 0.000) | 90% | 3.9 | 0.0142 | 0.0152 |
| strong | vague | on, no one answers | tuning | 13/30 | 27%–61% | 0/0 (p 1.000) | 93% | 4.1 | 0.0147 | 0.0339 |
| strong | vague | on, no one answers | held-out | 11/30 | 22%–54% | 0/0 (p 1.000) | 90% | 3.9 | 0.0143 | 0.0390 |
| strong | clear | off | tuning | 29/30 | 83%–99% | 0/0 (p 1.000) | 0% | 3.1 | 0.0121 | 0.0125 |
| strong | clear | off | held-out | 29/30 | 83%–99% | 0/0 (p 1.000) | 0% | 3.0 | 0.0118 | 0.0122 |
| strong | clear | on, user answers | tuning | 29/30 | 83%–99% | 0/0 (p 1.000) | 3% | 3.1 | 0.0127 | 0.0131 |
| strong | clear | on, user answers | held-out | 29/30 | 83%–99% | 0/0 (p 1.000) | 0% | 3.0 | 0.0123 | 0.0128 |
| strong | clear | on, no one answers | tuning | 29/30 | 83%–99% | 0/0 (p 1.000) | 3% | 3.1 | 0.0127 | 0.0131 |
| strong | clear | on, no one answers | held-out | 29/30 | 83%–99% | 0/0 (p 1.000) | 0% | 3.0 | 0.0123 | 0.0128 |
