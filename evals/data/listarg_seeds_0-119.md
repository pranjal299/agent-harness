# listarg, seeds 0-119 (360 runs a config)

| config | success | 95% CI | silent wrong values | record_update calls | cost a run | success vs preset |
|---|---|---|---|---|---|---|
| recommended | 99% | 98-100% | 0/360 | 0.99 | $0.0108 | +0.0 [+0.0, +0.0] |
| recommended-list_shape_repair | 79% | 75-83% | 74/360 | 1.00 | $0.0110 | -20.3 [-27.5, -13.6] |
| recommended-strict_schema | 99% | 97-99% | 0/360 | 0.99 | $0.0116 | -0.8 [-2.2, +0.0] |
| minimal | 96% | 93-97% | 0/360 | 0.96 | $0.0103 | -3.9 [-7.8, -0.6] |

By profile, success (preset / -list_shape_repair / -strict_schema):
- weak: 99% / 79% / 98%
- mid: 99% / 79% / 98%
- strong: 100% / 79% / 100%

By schema, success (preset / -list_shape_repair):
- tags: 98% / 63%
- states: 100% / 99%
- emails: 100% / 80%
- labels: 100% / 74%

Exits under -list_shape_repair: done_right 285, done_wrong 75
