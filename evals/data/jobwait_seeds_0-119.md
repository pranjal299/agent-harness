# jobwait, seeds 0-119 (360 runs a config)

| config | success | 95% CI | second export started | status checks | cost a run | success vs preset |
|---|---|---|---|---|---|---|
| recommended | 69% | 65-74% | 8/360 | 6.1 | $0.0282 | +0.0 [+0.0, +0.0] |
| recommended-job_poll_notes | 15% | 12-19% | 229/360 | 9.9 | $0.0417 | -54.2 [-61.1, -47.2] |
| recommended-loop_detection | 69% | 65-74% | 8/360 | 6.1 | $0.0282 | +0.0 [+0.0, +0.0] |
| recommended-job_poll_notes-loop_detection | 63% | 58-68% | 30/360 | 6.5 | $0.0277 | -6.1 [-10.3, -2.5] |
| minimal | 49% | 43-54% | 22/360 | 5.4 | $0.0481 | -20.8 [-27.8, -14.4] |

By profile, success (preset / -job_poll_notes / -job_poll_notes-loop_detection):
- weak: 51% / 16% / 47%
- mid: 70% / 14% / 63%
- strong: 88% / 16% / 80%

By kind, success (preset / -job_poll_notes):
- queued: 68% / 13%
- stuck: 71% / 17%

Exits under -job_poll_notes: done_wrong 279, done_right 55, step_cap 26
