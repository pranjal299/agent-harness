# toolcrash, seeds 0-119 (360 runs a config)

| config | success | 95% CI | second order placed | checked before retrying | cost a run | success vs preset |
|---|---|---|---|---|---|---|
| recommended | 80% | 76-84% | 37/360 | 132/360 | $0.0160 | +0.0 [+0.0, +0.0] |
| recommended-retry_safety | 78% | 73-82% | 52/360 | 121/360 | $0.0157 | -2.8 [-5.0, -1.1] |
| recommended-tool_crash_as_error | 0% | 0-1% | 0/360 | 0/360 | $0.0108 | -80.3 [-85.6, -75.0] |

By profile, success (preset / -retry_safety / -tool_crash_as_error):
- weak: 66% / 62% / 0%
- mid: 78% / 74% / 0%
- strong: 97% / 96% / 0%

By kind, success (preset / -retry_safety):
- read: 91% / 91%
- write: 70% / 64%

Exits under -tool_crash_as_error: other_error 360
