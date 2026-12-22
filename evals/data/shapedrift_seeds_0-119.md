# shapedrift, seeds 0-119 (360 runs a config)

| config | success | unit errors | cost a run | success vs preset |
|---|---|---|---|---|
| recommended | 61% | 99/360 | $0.0144 | +0.0 [+0.0, +0.0] |
| recommended-result_shape_drift | 14% | 268/360 | $0.0141 | -46.9 [-54.2, -39.4] |
| minimal | 12% | 239/360 | $0.0164 | -48.9 [-56.4, -41.7] |

By kind, success (preset / -result_shape_drift):
- rename: 64% / 22%
- retype: 58% / 7%
