# shapedrift, seeds 1000-1119 (360 runs a config)

| config | success | unit errors | cost a run | success vs preset |
|---|---|---|---|---|
| recommended | 60% | 95/360 | $0.0145 | +0.0 [+0.0, +0.0] |
| recommended-result_shape_drift | 14% | 260/360 | $0.0142 | -45.8 [-53.1, -38.3] |
| minimal | 15% | 238/360 | $0.0179 | -44.7 [-52.2, -37.2] |

By kind, success (preset / -result_shape_drift):
- rename: 64% / 26%
- retype: 55% / 2%
