# toolcrash, seeds 1000-1119 (360 runs a config)

| config | success | 95% CI | second order placed | checked before retrying | cost a run | success vs preset |
|---|---|---|---|---|---|---|
| recommended | 80% | 76-84% | 38/360 | 128/360 | $0.0157 | +0.0 [+0.0, +0.0] |
| recommended-retry_safety | 76% | 72-80% | 55/360 | 114/360 | $0.0154 | -3.6 [-6.4, -1.4] |
| recommended-tool_crash_as_error | 0% | 0-1% | 0/360 | 0/360 | $0.0108 | -80.0 [-85.6, -73.9] |

By profile, success (preset / -retry_safety / -tool_crash_as_error):
- weak: 64% / 61% / 0%
- mid: 81% / 77% / 0%
- strong: 95% / 92% / 0%

By kind, success (preset / -retry_safety):
- read: 94% / 94%
- write: 66% / 58%

Exits under -tool_crash_as_error: other_error 360
