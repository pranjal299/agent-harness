# Planner pass: a separate planning call writes the to-do list

1620 episodes, seeds 0..29, planbrief brief of 300 lines, simulated model, 77s. W/L is per seed against `recommended`. Full plan = the planning call listed all ten deliverables. Planner tokens are the planning call's input; the strong-planner arm prices them like the executor's (see the module docstring).

## planbrief

| arm | profile | success | 95% CI | W/L | p | cost $ | $/solved | steps | full plan | planner tok |
|---|---|---|---|---|---|---|---|---|---|---|
| recommended | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.258 | 0.258 | 28.0 | – | 0 |
| recommended | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.241 | 0.241 | 24.9 | – | 0 |
| recommended | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.231 | 0.231 | 23.1 | – | 0 |
| +planner_pass | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.292 | 0.292 | 28.0 | 26/30 | 4858 |
| +planner_pass | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.275 | 0.275 | 24.9 | 30/30 | 4858 |
| +planner_pass | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.265 | 0.265 | 23.2 | 30/30 | 4858 |
| +planner_pass, strong planner | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.292 | 0.292 | 28.0 | 30/30 | 4858 |
| +planner_pass, strong planner | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.275 | 0.275 | 24.9 | 30/30 | 4858 |
| +planner_pass, strong planner | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.265 | 0.265 | 23.1 | 30/30 | 4858 |
| +request_checklist | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.258 | 0.258 | 28.0 | – | 0 |
| +request_checklist | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.241 | 0.241 | 24.9 | – | 0 |
| +request_checklist | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.231 | 0.231 | 23.1 | – | 0 |
| +critic_review | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.323 | 0.323 | 28.0 | – | 0 |
| +critic_review | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.285 | 0.285 | 25.0 | – | 0 |
| +critic_review | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.267 | 0.267 | 23.1 | – | 0 |
| -todo_recitation | weak | 3/30 | 3%–26% | 0/27 | 0.000 | 0.115 | 1.147 | 14.7 | – | 0 |
| -todo_recitation | mid | 12/30 | 25%–58% | 0/18 | 0.000 | 0.130 | 0.325 | 16.8 | – | 0 |
| -todo_recitation | strong | 21/30 | 52%–83% | 0/9 | 0.004 | 0.144 | 0.205 | 18.7 | – | 0 |
| -completion_checklist | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.258 | 0.258 | 28.0 | – | 0 |
| -completion_checklist | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.241 | 0.241 | 24.9 | – | 0 |
| -completion_checklist | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.231 | 0.231 | 23.1 | – | 0 |
| -completion_checklist +planner_pass | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.292 | 0.292 | 28.0 | 26/30 | 4858 |
| -completion_checklist +planner_pass | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.275 | 0.275 | 24.9 | 30/30 | 4858 |
| -completion_checklist +planner_pass | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.265 | 0.265 | 23.2 | 30/30 | 4858 |
| -completion_checklist +planner_pass, strong planner | weak | 30/30 | 89%–100% | 0/0 | 1.000 | 0.292 | 0.292 | 28.0 | 30/30 | 4858 |
| -completion_checklist +planner_pass, strong planner | mid | 30/30 | 89%–100% | 0/0 | 1.000 | 0.275 | 0.275 | 24.9 | 30/30 | 4858 |
| -completion_checklist +planner_pass, strong planner | strong | 30/30 | 89%–100% | 0/0 | 1.000 | 0.265 | 0.265 | 23.1 | 30/30 | 4858 |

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

