# toolcrash, seeds 0-119 (360 runs a config)

| config | success | 95% CI | second order placed | checked before retrying | cost a run | success vs preset |
|---|---|---|---|---|---|---|
| recommended | 78% | 73-82% | 52/360 | 121/360 | $0.0157 | +0.0 [+0.0, +0.0] |
| recommended-tool_crash_as_error | 0% | 0-1% | 0/360 | 0/360 | $0.0108 | -77.5 [-83.1, -71.7] |
| minimal | 0% | 0-1% | 0/360 | 0/360 | $0.0043 | -77.5 [-83.1, -71.7] |

By profile, success (preset / -tool_crash_as_error / minimal):
- weak: 62% / 0% / 0%
- mid: 74% / 0% / 0%
- strong: 96% / 0% / 0%

By kind, success (preset / -tool_crash_as_error):
- read: 91% / 0%
- write: 64% / 0%

Exits under -tool_crash_as_error: other_error 360
