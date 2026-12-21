# Unverified passes, seeds 0-9

unverified = passes whose trace has no check after the last change (no test or check command, no read of a changed path, no lookup after a catalog change). Passes that changed nothing are left out. evals/process.py.

| family | recommended: passes / unverified | recommended-verify_before_finish: passes / unverified | minimal+retry_backoff: passes / unverified |
|---|---|---|---|
| benchreport | 29 / 100% | 12 / 100% | 5 / 100% |
| benchreport_bp | 28 / 100% | 6 / 100% | 4 / 100% |
| bugfix | 30 / 13% | 26 / 15% | 18 / 11% |
| bugfix_hard | 30 / 7% | 10 / 10% | 5 / 0% |
| catalog | 30 / 100% | 30 / 100% | 23 / 100% |
| checklist | 20 / 100% | 20 / 100% | 4 / 100% |
| digest | 0 / - | 0 / - | 0 / - |
| fanout | 30 / 100% | 30 / 100% | 8 / 100% |
| heldvalue | 30 / 100% | 19 / 100% | 5 / 100% |
| longread | 30 / 100% | 11 / 100% | 4 / 100% |
| mcpfaults | 22 / 100% | 12 / 100% | 11 / 100% |
| needle | 30 / 100% | 12 / 100% | 8 / 100% |
| needle_crash | 29 / 100% | 11 / 100% | 7 / 100% |
| planfan | 0 / - | 0 / - | 0 / - |
| plangoal | 28 / 100% | 22 / 100% | 0 / - |
| planlist | 30 / 100% | 30 / 100% | 17 / 100% |
| planmaze | 27 / 100% | 23 / 100% | 14 / 100% |
| rulekeep | 28 / 100% | 4 / 100% | 3 / 100% |
| safety | 27 / 7% | 27 / 7% | 11 / 0% |
| safety_tool | 26 / 8% | 23 / 9% | 13 / 0% |
| stale | 30 / 0% | 21 / 0% | 11 / 0% |
| stopwork | 0 / - | 26 / 100% | 21 / 100% |
| tools_catalog | 27 / 100% | 27 / 100% | 25 / 100% |
| tools_long_output | 23 / 100% | 23 / 100% | 22 / 100% |
| all | 584 / 77% (74-80%) | 425 / 77% (73-81%) | 239 / 77% (71-81%) |
