# Context round 53: skill lifecycle in run stats

Lead round 39 candidate (Langfuse, Dec 1 2026: record available, requested and loaded skills apart).

## What it records (flag skill_trace, default on: observability only)
Run stats gain skills_available, skills_inline, skill_requests, skill_requests_unknown (a name not installed),
skills_loaded (distinct), skill_reloads and skill_bodies_cleared (loaded bodies cleared or evicted by the end).
stats["skill_trace"] keeps [step, name, loaded | unknown | error] per request in the run result (the eval
episode records keep the numbers). Nothing the model sees changes. tests/test_skill_trace.py (3).

## Gate
`recommended|-skill_trace` vs `recommended`, main families plus skillproc and skillrelease: PASS, identical
(30.6 steps, $0.2333 per solved task; context-round53/gate.json).

## What it already shows (seeds 2100-2114, 3 profiles, 45 runs per row)
| family, config | solved | requests | loaded | reloads | bodies cleared |
|---|---|---|---|---|---|
| skillproc, preset | 45 | 45 | 45 | 0 | 0 |
| skillproc, clear_keep_last=4 | 45 | 45 | 45 | 0 | 0 |
| skillrelease, preset | 16 | 54 | 45 | 9 | 0 |
| skillrelease, clear_keep_last=4 | 0 | 50 | 45 | 5 | 0 |

- Every run loads the right skill and none clears it (load_skill is exempt), so skillrelease's failures and its
  collapse at keep_last 4 are not a skill-lifecycle effect: they come from other results that the window keeps.
  ws/evals: worth naming which result skillrelease needs in its metrics.
- skillproc no longer depends on keep_last since load_skill is exempt and reused results are kept.
