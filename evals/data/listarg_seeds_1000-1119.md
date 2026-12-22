# listarg, seeds 1000-1119 (360 runs a config)

| config | success | 95% CI | silent wrong values | record_update calls | cost a run | success vs preset |
|---|---|---|---|---|---|---|
| recommended | 99% | 98-100% | 0/360 | 0.99 | $0.0109 | +0.0 [+0.0, +0.0] |
| recommended-list_shape_repair | 74% | 70-79% | 91/360 | 1.00 | $0.0109 | -25.0 [-32.8, -17.5] |
| recommended-strict_schema | 99% | 97-99% | 0/360 | 0.99 | $0.0116 | -0.8 [-2.5, +0.0] |
| minimal | 96% | 93-97% | 0/360 | 0.96 | $0.0103 | -3.9 [-7.2, -1.1] |

By profile, success (preset / -list_shape_repair / -strict_schema):
- weak: 98% / 73% / 98%
- mid: 100% / 75% / 99%
- strong: 100% / 75% / 99%

By schema, success (preset / -list_shape_repair):
- tags: 98% / 62%
- states: 100% / 100%
- emails: 100% / 63%
- labels: 100% / 72%

Exits under -list_shape_repair: done_right 268, done_wrong 92
