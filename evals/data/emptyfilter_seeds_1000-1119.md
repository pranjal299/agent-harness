# emptyfilter, seeds 1000-1119 (360 runs a config)

| config | success | wrong "0" answers | steps | cost a run | success vs preset |
|---|---|---|---|---|---|
| recommended | 61% | 83/360 | 4.72 | $0.0160 | +0.0 [+0.0, +0.0] |
| recommended-empty_result_value_hints | 9% | 277/360 | 4.14 | $0.0145 | -51.7 [-59.4, -44.2] |
| recommended-schema_from_prose | 61% | 83/360 | 4.72 | $0.0160 | +0.0 [+0.0, +0.0] |
| minimal | 7% | 249/360 | 3.92 | $0.0194 | -53.6 [-61.1, -45.8] |

By wording, success (preset / -empty_result_value_hints):
- canceled: 62% / 7%
- Shipped: 62% / 17%
- high-priority: 53% / 12%
- on hold: 64% / 0%
