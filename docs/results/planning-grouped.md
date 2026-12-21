# Grouped to-do list on a long plan (planpages)

720 episodes, simulated model, 92s. W/L is per seed against `flat`. Misread rates and the grouped factor are modelled (see the module docstring); the "no reread gain" arm sets the factor to 1.0, so its difference from flat is the text alone. Rereads = spec reads for an item already written; input = input tokens incl. cache reads/writes.

| seeds | arm | profile | success | 95% CI | W/L | p | cost $ | $/solved | steps | input | rereads | rewrites |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| seeds 0-29 | no plan | weak | 0/30 | 0%–11% | 0/24 | 0.000 | 0.081 | n/a | 14.0 | 74k | 0.00 | 0.00 |
| seeds 0-29 | no plan | mid | 4/30 | 5%–30% | 0/26 | 0.000 | 0.150 | 1.127 | 24.9 | 151k | 0.00 | 0.00 |
| seeds 0-29 | no plan | strong | 15/30 | 33%–67% | 0/15 | 0.000 | 0.229 | 0.458 | 36.9 | 240k | 0.00 | 0.00 |
| seeds 0-29 | flat | weak | 24/30 | 63%–90% | 0/0 | 1.000 | 0.852 | 1.065 | 60.9 | 1047k | 0.00 | 0.00 |
| seeds 0-29 | flat | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.824 | 0.824 | 58.1 | 986k | 0.00 | 0.00 |
| seeds 0-29 | flat | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.789 | 0.789 | 55.5 | 935k | 0.00 | 0.00 |
| seeds 0-29 | grouped | weak | 24/30 | 63%–90% | 0/0 | 1.000 | 0.849 | 1.062 | 60.9 | 1048k | 0.00 | 0.00 |
| seeds 0-29 | grouped | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.818 | 0.818 | 58.1 | 989k | 0.00 | 0.00 |
| seeds 0-29 | grouped | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.778 | 0.778 | 55.5 | 938k | 0.00 | 0.00 |
| seeds 0-29 | grouped, no reread gain | weak | 24/30 | 63%–90% | 0/0 | 1.000 | 0.849 | 1.062 | 60.9 | 1048k | 0.00 | 0.00 |
| seeds 0-29 | grouped, no reread gain | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.818 | 0.818 | 58.1 | 989k | 0.00 | 0.00 |
| seeds 0-29 | grouped, no reread gain | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.778 | 0.778 | 55.5 | 938k | 0.00 | 0.00 |
| seeds 100-129 | no plan | weak | 0/30 | 0%–11% | 0/26 | 0.000 | 0.090 | n/a | 15.3 | 86k | 0.00 | 0.00 |
| seeds 100-129 | no plan | mid | 4/30 | 5%–30% | 0/26 | 0.000 | 0.164 | 1.234 | 27.2 | 167k | 0.00 | 0.00 |
| seeds 100-129 | no plan | strong | 17/30 | 39%–73% | 0/13 | 0.000 | 0.263 | 0.464 | 42.5 | 278k | 0.00 | 0.00 |
| seeds 100-129 | flat | weak | 26/30 | 70%–95% | 0/0 | 1.000 | 0.859 | 0.991 | 61.5 | 1056k | 0.00 | 0.00 |
| seeds 100-129 | flat | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.830 | 0.830 | 58.3 | 991k | 0.00 | 0.00 |
| seeds 100-129 | flat | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.786 | 0.786 | 55.7 | 938k | 0.00 | 0.00 |
| seeds 100-129 | grouped | weak | 26/30 | 70%–95% | 0/0 | 1.000 | 0.856 | 0.988 | 61.5 | 1057k | 0.00 | 0.00 |
| seeds 100-129 | grouped | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.823 | 0.823 | 58.3 | 993k | 0.00 | 0.00 |
| seeds 100-129 | grouped | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.775 | 0.775 | 55.7 | 941k | 0.00 | 0.00 |
| seeds 100-129 | grouped, no reread gain | weak | 26/30 | 70%–95% | 0/0 | 1.000 | 0.856 | 0.988 | 61.5 | 1057k | 0.00 | 0.00 |
| seeds 100-129 | grouped, no reread gain | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.823 | 0.823 | 58.3 | 993k | 0.00 | 0.00 |
| seeds 100-129 | grouped, no reread gain | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.775 | 0.775 | 55.7 | 941k | 0.00 | 0.00 |
