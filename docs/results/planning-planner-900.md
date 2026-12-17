# Planner pass: a separate planning call writes the to-do list

1620 episodes, seeds 0..29, planbrief brief of 900 lines, simulated model, 82s. W/L is per seed against `recommended`. Full plan = the planning call listed all ten deliverables. Planner tokens are the planning call's input; the strong-planner arm prices them like the executor's (see the module docstring).

## planbrief

| arm | profile | success | 95% CI | W/L | p | cost $ | $/solved | steps | full plan | planner tok |
|---|---|---|---|---|---|---|---|---|---|---|
| recommended | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.361 | 0.361 | 28.1 | – | 0 |
| recommended | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.337 | 0.337 | 24.9 | – | 0 |
| recommended | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.323 | 0.323 | 23.1 | – | 0 |
| +planner_pass | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.449 | 0.449 | 28.0 | 9/30 | 13884 |
| +planner_pass | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.425 | 0.425 | 24.9 | 22/30 | 13884 |
| +planner_pass | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.411 | 0.411 | 23.2 | 28/30 | 13884 |
| +planner_pass, strong planner | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.450 | 0.450 | 28.0 | 30/30 | 13884 |
| +planner_pass, strong planner | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.425 | 0.425 | 24.9 | 30/30 | 13884 |
| +planner_pass, strong planner | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.411 | 0.411 | 23.1 | 30/30 | 13884 |
| +request_checklist | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.361 | 0.361 | 28.1 | – | 0 |
| +request_checklist | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.337 | 0.337 | 24.9 | – | 0 |
| +request_checklist | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.323 | 0.323 | 23.1 | – | 0 |
| +critic_review | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.538 | 0.538 | 28.0 | – | 0 |
| +critic_review | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.452 | 0.452 | 25.0 | – | 0 |
| +critic_review | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.415 | 0.415 | 23.1 | – | 0 |
| -todo_recitation | weak | 3/30 | 3%–26% | 0/27 | 0.000 | 0.184 | 1.838 | 14.6 | – | 0 |
| -todo_recitation | mid | 10/30 | 19%–51% | 0/20 | 0.000 | 0.205 | 0.616 | 16.7 | – | 0 |
| -todo_recitation | strong | 21/30 | 52%–83% | 0/9 | 0.004 | 0.224 | 0.320 | 18.7 | – | 0 |
| -completion_checklist | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.361 | 0.361 | 28.1 | – | 0 |
| -completion_checklist | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.337 | 0.337 | 24.9 | – | 0 |
| -completion_checklist | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.323 | 0.323 | 23.1 | – | 0 |
| -completion_checklist +planner_pass | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.449 | 0.449 | 28.0 | 9/30 | 13884 |
| -completion_checklist +planner_pass | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.425 | 0.425 | 24.9 | 22/30 | 13884 |
| -completion_checklist +planner_pass | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.411 | 0.411 | 23.2 | 28/30 | 13884 |
| -completion_checklist +planner_pass, strong planner | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.450 | 0.450 | 28.0 | 30/30 | 13884 |
| -completion_checklist +planner_pass, strong planner | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.425 | 0.425 | 24.9 | 30/30 | 13884 |
| -completion_checklist +planner_pass, strong planner | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.411 | 0.411 | 23.1 | 30/30 | 13884 |

## planlist

| arm | profile | success | 95% CI | W/L | p | cost $ | $/solved | steps | full plan | planner tok |
|---|---|---|---|---|---|---|---|---|---|---|
| recommended | weak | 29/30 | 83%–99% | 0/0 | 1.000 | 0.205 | 0.212 | 27.5 | – | 0 |
| recommended | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.193 | 0.193 | 24.7 | – | 0 |
| recommended | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.185 | 0.185 | 22.9 | – | 0 |
| +planner_pass | weak | 29/30 | 83%–99% | 0/0 | 1.000 | 0.211 | 0.218 | 27.6 | 30/30 | 193 |
| +planner_pass | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.199 | 0.199 | 24.7 | 30/30 | 193 |
| +planner_pass | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.191 | 0.191 | 22.9 | 30/30 | 193 |
| +planner_pass, strong planner | weak | 29/30 | 83%–99% | 0/0 | 1.000 | 0.211 | 0.218 | 27.5 | 30/30 | 193 |
| +planner_pass, strong planner | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.199 | 0.199 | 24.7 | 30/30 | 193 |
| +planner_pass, strong planner | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.191 | 0.191 | 22.9 | 30/30 | 193 |
| +request_checklist | weak | 30/30 | 89%–100% | 1/0 | 1.000 | 0.207 | 0.207 | 27.8 | – | 0 |
| +request_checklist | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.193 | 0.193 | 24.7 | – | 0 |
| +request_checklist | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.185 | 0.185 | 22.9 | – | 0 |
| +critic_review | weak | 30/30 | 89%–100% | 1/0 | 1.000 | 0.214 | 0.214 | 27.8 | – | 0 |
| +critic_review | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.200 | 0.200 | 24.7 | – | 0 |
| +critic_review | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.192 | 0.192 | 22.9 | – | 0 |
| -todo_recitation | weak | 7/30 | 12%–41% | 0/22 | 0.000 | 0.069 | 0.296 | 13.2 | – | 0 |
| -todo_recitation | mid | 14/30 | 30%–64% | 0/16 | 0.000 | 0.100 | 0.214 | 18.3 | – | 0 |
| -todo_recitation | strong | 24/30 | 63%–90% | 0/6 | 0.031 | 0.116 | 0.145 | 20.4 | – | 0 |
| -completion_checklist | weak | 29/30 | 83%–99% | 0/0 | 1.000 | 0.205 | 0.212 | 27.5 | – | 0 |
| -completion_checklist | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.193 | 0.193 | 24.7 | – | 0 |
| -completion_checklist | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.185 | 0.185 | 22.9 | – | 0 |
| -completion_checklist +planner_pass | weak | 29/30 | 83%–99% | 0/0 | 1.000 | 0.211 | 0.218 | 27.6 | 30/30 | 193 |
| -completion_checklist +planner_pass | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.199 | 0.199 | 24.7 | 30/30 | 193 |
| -completion_checklist +planner_pass | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.191 | 0.191 | 22.9 | 30/30 | 193 |
| -completion_checklist +planner_pass, strong planner | weak | 29/30 | 83%–99% | 0/0 | 1.000 | 0.211 | 0.218 | 27.5 | 30/30 | 193 |
| -completion_checklist +planner_pass, strong planner | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.199 | 0.199 | 24.7 | 30/30 | 193 |
| -completion_checklist +planner_pass, strong planner | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.191 | 0.191 | 22.9 | 30/30 | 193 |

