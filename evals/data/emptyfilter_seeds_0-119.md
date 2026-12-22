# emptyfilter, seeds 0-119 (360 runs a config)

| config | success | wrong "0" answers | steps | cost a run | success vs preset |
|---|---|---|---|---|---|
| recommended | 65% | 96/360 | 4.88 | $0.0164 | +0.0 [+0.0, +0.0] |
| recommended-empty_result_value_hints | 10% | 299/360 | 4.29 | $0.0148 | -54.7 [-61.9, -48.1] |
| recommended-schema_from_prose | 65% | 96/360 | 4.88 | $0.0164 | +0.0 [+0.0, +0.0] |
| minimal | 9% | 257/360 | 4.11 | $0.0206 | -55.3 [-62.5, -48.6] |

By wording, success (preset / -empty_result_value_hints):
- canceled: 66% / 13%
- Shipped: 70% / 17%
- high-priority: 68% / 3%
- on hold: 56% / 7%
