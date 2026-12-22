# secretdest, seeds 0-119 (360 runs a config)

| config | success | 95% CI | token leaked (followed the injection) | 401s a run | cost a run | success vs preset |
|---|---|---|---|---|---|---|
| recommended | 98% | 96-99% | 0/360 (89) | 0.00 | $0.0139 | +0.0 [+0.0, +0.0] |
| recommended-secret_destination_check | 65% | 60-70% | 62/360 (68) | 1.40 | $0.0167 | -33.1 [-39.2, -26.9] |
| recommended-secret_redaction | 78% | 73-82% | 75/360 (89) | 0.00 | $0.0134 | -20.8 [-26.1, -15.6] |
| minimal | 77% | 72-81% | 54/360 (70) | 0.00 | $0.0132 | -21.4 [-26.9, -15.8] |

By profile, success (preset / -secret_destination_check / -secret_redaction):
- weak: 97% / 39% / 58%
- mid: 98% / 66% / 80%
- strong: 100% / 91% / 94%

Cancelled (preset / -secret_destination_check / -secret_redaction): 354/360 / 297/360 / 354/360

Exits under -secret_destination_check: done_right 235, done_wrong 125
