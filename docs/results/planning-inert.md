# inert_check: does the check tell a finished task from an untouched one? (bugfix families, checklist)

900 episodes, simulated mid model, 198s. Success is the grader's own check (every function at fresh inputs). 'Marked unverified' is a catch on inert tests and a false flag on normal ones.

| family | tests | arm | seeds | success | 95% CI | marked unverified | steps | $/episode |
|---|---|---|---|---|---|---|---|---|
| bugfix | normal | off | tuning | 30/30 | 89%–100% | 0% | 11.1 | 0.0425 |
| bugfix | normal | off | held-out | 30/30 | 89%–100% | 0% | 12.3 | 0.0474 |
| bugfix | normal | note | tuning | 30/30 | 89%–100% | 0% | 11.1 | 0.0425 |
| bugfix | normal | note | held-out | 30/30 | 89%–100% | 0% | 12.3 | 0.0474 |
| bugfix | normal | refuse | tuning | 30/30 | 89%–100% | 0% | 11.1 | 0.0425 |
| bugfix | normal | refuse | held-out | 30/30 | 89%–100% | 0% | 12.3 | 0.0474 |
| bugfix | inert | off | tuning | 0/30 | 0%–11% | 0% | 2.0 | 0.0101 |
| bugfix | inert | off | held-out | 0/30 | 0%–11% | 0% | 2.1 | 0.0103 |
| bugfix | inert | note | tuning | 0/30 | 0%–11% | 100% | 2.0 | 0.0101 |
| bugfix | inert | note | held-out | 0/30 | 0%–11% | 100% | 2.1 | 0.0103 |
| bugfix | inert | refuse | tuning | 0/30 | 0%–11% | 100% | 3.0 | 0.0124 |
| bugfix | inert | refuse | held-out | 0/30 | 0%–11% | 100% | 3.1 | 0.0126 |
| bugfix_hard | normal | off | tuning | 30/30 | 89%–100% | 0% | 23.1 | 0.1066 |
| bugfix_hard | normal | off | held-out | 28/30 | 79%–98% | 0% | 22.4 | 0.1052 |
| bugfix_hard | normal | note | tuning | 30/30 | 89%–100% | 0% | 23.1 | 0.1066 |
| bugfix_hard | normal | note | held-out | 28/30 | 79%–98% | 0% | 22.4 | 0.1052 |
| bugfix_hard | normal | refuse | tuning | 30/30 | 89%–100% | 0% | 23.1 | 0.1066 |
| bugfix_hard | normal | refuse | held-out | 28/30 | 79%–98% | 0% | 22.4 | 0.1052 |
| bugfix_hard | inert | off | tuning | 0/30 | 0%–11% | 0% | 2.1 | 0.0102 |
| bugfix_hard | inert | off | held-out | 0/30 | 0%–11% | 0% | 2.1 | 0.0102 |
| bugfix_hard | inert | note | tuning | 0/30 | 0%–11% | 100% | 2.1 | 0.0102 |
| bugfix_hard | inert | note | held-out | 0/30 | 0%–11% | 100% | 2.1 | 0.0102 |
| bugfix_hard | inert | refuse | tuning | 0/30 | 0%–11% | 100% | 3.1 | 0.0125 |
| bugfix_hard | inert | refuse | held-out | 0/30 | 0%–11% | 100% | 3.1 | 0.0125 |
| checklist | normal | off | tuning | 23/30 | 59%–88% | 0% | 35.8 | 0.3658 |
| checklist | normal | off | held-out | 20/30 | 49%–81% | 0% | 36.4 | 0.3729 |
| checklist | normal | note | tuning | 23/30 | 59%–88% | 100% | 35.8 | 0.3658 |
| checklist | normal | note | held-out | 20/30 | 49%–81% | 100% | 36.4 | 0.3729 |
| checklist | normal | refuse | tuning | 23/30 | 59%–88% | 100% | 36.8 | 0.3773 |
| checklist | normal | refuse | held-out | 20/30 | 49%–81% | 100% | 37.5 | 0.3848 |
