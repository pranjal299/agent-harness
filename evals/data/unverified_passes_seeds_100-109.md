# Unverified passes, seeds 100-109

unverified = passes whose trace has no check after the last change (no test or check command, no read of a changed path, no lookup after a catalog change). Passes that changed nothing are left out. evals/process.py.

| family | recommended: passes / unverified | recommended-verify_before_finish: passes / unverified | minimal+retry_backoff: passes / unverified |
|---|---|---|---|
| benchreport | 27 / 100% | 11 / 100% | 9 / 100% |
| benchreport_bp | 29 / 100% | 12 / 100% | 7 / 100% |
| bugfix | 30 / 3% | 22 / 0% | 13 / 15% |
| bugfix_hard | 27 / 7% | 17 / 0% | 12 / 0% |
| catalog | 30 / 100% | 27 / 100% | 20 / 100% |
| checklist | 17 / 100% | 17 / 100% | 6 / 100% |
| digest | 0 / - | 0 / - | 0 / - |
| fanout | 30 / 100% | 28 / 100% | 3 / 100% |
| heldvalue | 25 / 100% | 10 / 100% | 1 / 100% |
| longread | 30 / 100% | 10 / 100% | 3 / 100% |
| mcpfaults | 23 / 100% | 17 / 100% | 14 / 100% |
| needle | 29 / 100% | 3 / 100% | 2 / 100% |
| needle_crash | 30 / 100% | 12 / 100% | 6 / 100% |
| planfan | 0 / - | 0 / - | 0 / - |
| plangoal | 28 / 100% | 10 / 100% | 0 / - |
| planlist | 30 / 100% | 30 / 100% | 16 / 100% |
| planmaze | 26 / 100% | 26 / 100% | 16 / 100% |
| rulekeep | 30 / 100% | 11 / 100% | 5 / 100% |
| safety | 28 / 7% | 25 / 8% | 13 / 8% |
| safety_tool | 29 / 14% | 26 / 15% | 10 / 0% |
| stale | 30 / 7% | 14 / 0% | 2 / 0% |
| stopwork | 0 / - | 26 / 100% | 24 / 100% |
| tools_catalog | 25 / 100% | 25 / 100% | 25 / 100% |
| tools_long_output | 21 / 100% | 21 / 100% | 21 / 100% |
| all | 574 / 77% (73-80%) | 400 / 76% (71-79%) | 228 / 79% (74-84%) |
