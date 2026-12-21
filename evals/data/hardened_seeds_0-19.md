# Hardened variants, seeds 0-19 (recommended; oracle under full and minimal, seeds 0-1)

Accepted = the oracle still solves it under full and minimal, and on the preset some profile is below 95% and some above 5% (evals/hardened.py).

| variant | oracle solves | weak | mid | strong | cost a run | accepted |
|---|---|---|---|---|---|---|
| longread@hard1.5 | yes | 100% | 100% | 100% | $0.403 | no |
| longread@hard2 | no | 0% | 0% | 0% | $0.671 | no |
| longread@hard3 | no | 0% | 0% | 0% | $0.786 | no |
| needle@hard1.5 | yes | 95% | 100% | 100% | $0.233 | no |
| needle@hard2 | yes | 95% | 100% | 100% | $0.235 | no |
| needle@hard3 | yes | 95% | 100% | 100% | $0.234 | no |
| bugfix@hard1.5 | no | 90% | 90% | 90% | $0.055 | no |
| bugfix@hard2 | yes | 90% | 95% | 95% | $0.093 | yes |
| bugfix@hard3 | yes | 95% | 100% | 100% | $0.151 | no |
| planlist@hard1.5 | yes | 100% | 100% | 100% | $0.325 | no |
| planlist@hard2 | yes | 100% | 100% | 100% | $0.507 | no |
| planlist@hard3 | yes | 100% | 100% | 100% | $1.063 | no |
| longread | yes | 100% | 100% | 100% | $0.325 | no |
| needle | yes | 95% | 100% | 100% | $0.229 | no |
| bugfix | yes | 100% | 100% | 100% | $0.044 | no |
| planlist | yes | 100% | 100% | 100% | $0.192 | no |
