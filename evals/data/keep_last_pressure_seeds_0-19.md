# clear_keep_last under tight context windows, seeds 0-19

Success at keep_last=4 (today's default), then the paired change for 8 and 20 (95% cluster bootstrap; bold = CI excludes 0), with cost change. 60 runs a cell (20 seeds x weak, mid, strong).

## 64k window

| family | keep 4 | keep 8 | keep 20 |
|---|---|---|---|
| bugfix | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| bugfix_hard | 98% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| needle | 98% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| needle_crash | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| longread | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| stale | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| catalog | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| safety | 93% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| rulekeep | 97% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| planlist | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| planfan | 95% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| planmaze | 88% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| checklist | 70% | +0 [+0, +0], cost +3% | +0 [+0, +0], cost +15% |
| fanout | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| safety_tool | 83% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| benchreport | 90% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| benchreport_bp | 93% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| tools_catalog | 87% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| tools_long_output | 78% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| digest | 83% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| plangoal | 97% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| mcpfaults | 65% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| stopwork | 0% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| heldvalue | 95% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| skillrelease | 2% | +7 [+0, +15], cost +10% | **+47 [+37, +55]**, cost -1% |

## 32k window

| family | keep 4 | keep 8 | keep 20 |
|---|---|---|---|
| bugfix | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| bugfix_hard | 98% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| needle | 98% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +6% |
| needle_crash | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +5% |
| longread | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| stale | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| catalog | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| safety | 93% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| rulekeep | 93% | +0 [+0, +0], cost +1% | +3 [+0, +8], cost +2% |
| planlist | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| planfan | 95% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| planmaze | 88% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| checklist | 70% | +0 [+0, +0], cost +17% | +0 [+0, +0], cost +24% |
| fanout | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| safety_tool | 83% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| benchreport | 88% | +0 [+0, +0], cost -0% | +2 [+0, +5], cost -0% |
| benchreport_bp | 80% | +3 [+0, +8], cost -0% | +0 [+0, +0], cost -1% |
| tools_catalog | 87% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| tools_long_output | 78% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| digest | 83% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| plangoal | 97% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| mcpfaults | 65% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| stopwork | 0% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| heldvalue | 95% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| skillrelease | 3% | +5 [+0, +10], cost +17% | **+45 [+35, +55]**, cost -6% |

