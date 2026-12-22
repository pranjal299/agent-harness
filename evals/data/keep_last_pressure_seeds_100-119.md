# clear_keep_last under tight context windows, seeds 100-119 (families that moved on seeds 0-19)

Success at keep_last=4 (today's default), then the paired change for 8 and 20 (95% cluster bootstrap; bold = CI excludes 0), with cost change. 60 runs a cell (20 seeds x weak, mid, strong).

## 64k window

| family | keep 4 | keep 8 | keep 20 |
|---|---|---|---|
| needle | 98% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| needle_crash | 98% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| rulekeep | 100% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| checklist | 60% | +0 [+0, +0], cost +3% | +0 [+0, +0], cost +14% |
| benchreport | 85% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| benchreport_bp | 92% | +0 [+0, +0], cost +0% | +0 [+0, +0], cost +0% |
| skillrelease | 5% | +3 [+0, +8], cost +10% | **+40 [+32, +48]**, cost -1% |

## 32k window

| family | keep 4 | keep 8 | keep 20 |
|---|---|---|---|
| needle | 98% | +0 [+0, +0], cost +1% | +0 [+0, +0], cost +4% |
| needle_crash | 98% | +0 [+0, +0], cost +1% | +0 [+0, +0], cost +3% |
| rulekeep | 100% | +0 [+0, +0], cost +1% | +0 [+0, +0], cost +2% |
| checklist | 60% | +0 [+0, +0], cost +17% | +0 [+0, +0], cost +27% |
| benchreport | 80% | +2 [+0, +5], cost -0% | +2 [+0, +5], cost -0% |
| benchreport_bp | 87% | +0 [-5, +5], cost +0% | -2 [-5, +0], cost -0% |
| skillrelease | 5% | +3 [+0, +8], cost +15% | **+40 [+32, +48]**, cost -7% |

