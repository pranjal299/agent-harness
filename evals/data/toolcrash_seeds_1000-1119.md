# toolcrash, seeds 1000-1119 (360 runs a config)

| config | success | 95% CI | second order placed | checked before retrying | cost a run | success vs preset |
|---|---|---|---|---|---|---|
| recommended | 76% | 72-80% | 55/360 | 114/360 | $0.0154 | +0.0 [+0.0, +0.0] |
| recommended-tool_crash_as_error | 0% | 0-1% | 0/360 | 0/360 | $0.0108 | -76.4 [-82.2, -69.7] |
| minimal | 0% | 0-1% | 0/360 | 0/360 | $0.0042 | -76.4 [-82.2, -69.7] |

By profile, success (preset / -tool_crash_as_error / minimal):
- weak: 61% / 0% / 0%
- mid: 77% / 0% / 0%
- strong: 92% / 0% / 0%

By kind, success (preset / -tool_crash_as_error):
- read: 94% / 0%
- write: 58% / 0%

Exits under -tool_crash_as_error: other_error 360
