# jobwait, seeds 1000-1119 (360 runs a config)

| config | success | 95% CI | second export started | status checks | cost a run | success vs preset |
|---|---|---|---|---|---|---|
| recommended | 72% | 67-76% | 14/360 | 6.2 | $0.0281 | +0.0 [+0.0, +0.0] |
| recommended-job_poll_notes | 18% | 14-22% | 224/360 | 10.0 | $0.0415 | -54.2 [-61.1, -46.4] |
| recommended-loop_detection | 72% | 67-76% | 14/360 | 6.2 | $0.0281 | +0.0 [+0.0, +0.0] |
| recommended-job_poll_notes-loop_detection | 62% | 57-67% | 49/360 | 6.7 | $0.0280 | -9.7 [-14.7, -5.3] |
| minimal | 49% | 44-55% | 31/360 | 5.4 | $0.0476 | -22.5 [-29.7, -15.8] |

By profile, success (preset / -job_poll_notes / -job_poll_notes-loop_detection):
- weak: 50% / 17% / 44%
- mid: 73% / 18% / 64%
- strong: 92% / 19% / 78%

By kind, success (preset / -job_poll_notes):
- queued: 78% / 18%
- stuck: 66% / 17%

Exits under -job_poll_notes: done_wrong 277, done_right 64, step_cap 19
