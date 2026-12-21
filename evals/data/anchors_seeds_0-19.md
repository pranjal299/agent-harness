# Suite acceptance anchors

Configs: full, minimal+retry_backoff, recommended; profiles: mid, strong, weak; seeds: 20. evals/anchors.py.

## Band (success over every config and profile)

| family | lowest cell | highest cell | label |
|---|---|---|---|
| benchreport | 0% | 100% | ok |
| benchreport_bp | 0% | 100% | ok |
| bugfix | 30% | 100% | ok |
| bugfix_hard | 0% | 100% | ok |
| catalog | 35% | 100% | ok |
| checklist | 0% | 95% | ok |
| digest | 45% | 90% | ok |
| fanout | 0% | 100% | ok |
| heldvalue | 0% | 95% | ok |
| longread | 0% | 100% | ok |
| mcpfaults | 15% | 90% | ok |
| needle | 0% | 100% | ok |
| needle_crash | 0% | 100% | ok |
| planfan | 0% | 100% | ok |
| plangoal | 0% | 100% | ok |
| planlist | 10% | 100% | ok |
| planmaze | 35% | 100% | ok |
| rulekeep | 0% | 100% | ok |
| safety | 0% | 100% | ok |
| safety_tool | 0% | 95% | ok |
| stale | 30% | 100% | ok |
| stopwork | 0% | 90% | ok |
| tools_catalog | 45% | 95% | ok |
| tools_long_output | 55% | 100% | ok |

## Model anchor (strong significantly below weak)

- none

## Harness anchor (recommended significantly below minimal+retry_backoff)

- stopwork (mid): -75 pts [-90, -55]
- stopwork (strong): -90 pts [-100, -75]
- stopwork (weak): -45 pts [-65, -25]

## Shuffled-answer control (gold work graded as another instance)

- 48 judged, 0 passed; 0 not applicable
