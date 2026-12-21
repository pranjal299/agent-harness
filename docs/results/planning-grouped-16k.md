# Grouped to-do list on a long plan (planpages)

720 episodes, simulated model, 77s. W/L is per seed against `flat`. Misread rates and the grouped factor are modelled (see the module docstring); the "no reread gain" arm sets the factor to 1.0, so its difference from flat is the text alone. Rereads = spec reads for an item already written; input = input tokens incl. cache reads/writes.

| seeds | arm | profile | success | 95% CI | W/L | p | cost $ | $/solved | steps | input | rereads | rewrites |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| seeds 0-29 | no plan | weak | 0/30 | 0%–11% | 0/10 | 0.002 | 0.081 | n/a | 14.0 | 74k | 0.00 | 0.00 |
| seeds 0-29 | no plan | mid | 4/30 | 5%–30% | 0/21 | 0.000 | 0.150 | 1.127 | 24.9 | 151k | 0.00 | 0.00 |
| seeds 0-29 | no plan | strong | 15/30 | 33%–67% | 0/15 | 0.000 | 0.229 | 0.458 | 36.9 | 240k | 0.00 | 0.00 |
| seeds 0-29 | flat | weak | 10/30 | 19%–51% | 0/0 | 1.000 | 0.847 | 2.542 | 59.0 | 561k | 5.97 | 1.40 |
| seeds 0-29 | flat | mid | 25/30 | 66%–93% | 0/0 | 1.000 | 0.873 | 1.048 | 59.0 | 556k | 3.23 | 1.47 |
| seeds 0-29 | flat | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.857 | 0.857 | 56.4 | 528k | 0.83 | 0.00 |
| seeds 0-29 | grouped | weak | 17/30 | 39%–73% | 9/2 | 0.065 | 0.825 | 1.457 | 58.5 | 553k | 2.80 | 0.57 |
| seeds 0-29 | grouped | mid | 28/30 | 79%–98% | 3/0 | 0.250 | 0.853 | 0.914 | 58.3 | 546k | 1.50 | 0.37 |
| seeds 0-29 | grouped | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.839 | 0.839 | 55.8 | 518k | 0.30 | 0.00 |
| seeds 0-29 | grouped, no reread gain | weak | 10/30 | 19%–51% | 0/0 | 1.000 | 0.845 | 2.534 | 59.0 | 561k | 5.80 | 1.13 |
| seeds 0-29 | grouped, no reread gain | mid | 25/30 | 66%–93% | 0/0 | 1.000 | 0.870 | 1.044 | 59.0 | 555k | 3.23 | 1.47 |
| seeds 0-29 | grouped, no reread gain | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.851 | 0.851 | 56.4 | 525k | 0.83 | 0.00 |
| seeds 100-129 | no plan | weak | 0/30 | 0%–11% | 0/5 | 0.062 | 0.090 | n/a | 15.3 | 86k | 0.00 | 0.00 |
| seeds 100-129 | no plan | mid | 4/30 | 5%–30% | 3/21 | 0.000 | 0.164 | 1.234 | 27.2 | 167k | 0.00 | 0.00 |
| seeds 100-129 | no plan | strong | 17/30 | 39%–73% | 4/12 | 0.077 | 0.263 | 0.464 | 42.5 | 278k | 0.00 | 0.00 |
| seeds 100-129 | flat | weak | 5/30 | 7%–34% | 0/0 | 1.000 | 0.867 | 5.200 | 60.7 | 579k | 6.83 | 2.03 |
| seeds 100-129 | flat | mid | 22/30 | 56%–86% | 0/0 | 1.000 | 0.857 | 1.168 | 57.3 | 543k | 3.20 | 1.03 |
| seeds 100-129 | flat | strong | 25/30 | 66%–93% | 0/0 | 1.000 | 0.828 | 0.993 | 54.4 | 508k | 1.20 | 0.67 |
| seeds 100-129 | grouped | weak | 17/30 | 39%–73% | 12/0 | 0.000 | 0.854 | 1.507 | 60.5 | 573k | 3.37 | 1.00 |
| seeds 100-129 | grouped | mid | 25/30 | 66%–93% | 4/1 | 0.375 | 0.826 | 0.991 | 56.5 | 527k | 1.50 | 0.63 |
| seeds 100-129 | grouped | strong | 26/30 | 70%–95% | 1/0 | 1.000 | 0.812 | 0.937 | 54.1 | 501k | 0.60 | 0.37 |
| seeds 100-129 | grouped, no reread gain | weak | 6/30 | 10%–37% | 1/0 | 1.000 | 0.865 | 4.324 | 60.7 | 579k | 6.83 | 2.03 |
| seeds 100-129 | grouped, no reread gain | mid | 22/30 | 56%–86% | 0/0 | 1.000 | 0.853 | 1.163 | 57.3 | 542k | 3.20 | 1.03 |
| seeds 100-129 | grouped, no reread gain | strong | 25/30 | 66%–93% | 0/0 | 1.000 | 0.823 | 0.987 | 54.4 | 506k | 1.20 | 0.67 |
