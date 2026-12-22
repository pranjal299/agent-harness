# Claim-proof gap: finished with no check after the last edit (recommended preset)

1440 episodes, simulated model, 182s. Of finished runs that edited files: how many ran no check after the last edit, and how many never ran one. 'Task check' says whether the harness runs the task's own check at finish anyway (verify_before_finish).

| family | task check | profile | finished with edits | no check after last edit | never checked | success among unchecked |
|---|---|---|---|---|---|---|
| benchreport | yes | weak | 20 | 20 | 20 | 16/20 |
| benchreport | yes | mid | 20 | 20 | 20 | 20/20 |
| benchreport | yes | strong | 20 | 20 | 20 | 20/20 |
| benchreport_bp | yes | weak | 20 | 20 | 20 | 18/20 |
| benchreport_bp | yes | mid | 20 | 20 | 20 | 19/20 |
| benchreport_bp | yes | strong | 20 | 20 | 20 | 20/20 |
| bugfix | yes | weak | 20 | 2 | 0 | 2/2 |
| bugfix | yes | mid | 20 | 2 | 0 | 2/2 |
| bugfix | yes | strong | 20 | 1 | 0 | 1/1 |
| bugfix_hard | yes | weak | 18 | 0 | 0 | – |
| bugfix_hard | yes | mid | 19 | 2 | 0 | 2/2 |
| bugfix_hard | yes | strong | 19 | 1 | 0 | 1/1 |
| checklist | yes | weak | 19 | 19 | 19 | 6/19 |
| checklist | yes | mid | 20 | 20 | 20 | 14/20 |
| checklist | yes | strong | 20 | 20 | 20 | 17/20 |
| fanout | yes | weak | 20 | 20 | 20 | 20/20 |
| fanout | yes | mid | 20 | 20 | 20 | 20/20 |
| fanout | yes | strong | 20 | 20 | 20 | 20/20 |
| heldvalue | yes | weak | 20 | 20 | 20 | 17/20 |
| heldvalue | yes | mid | 20 | 20 | 20 | 18/20 |
| heldvalue | yes | strong | 20 | 20 | 20 | 20/20 |
| longread | yes | weak | 20 | 20 | 20 | 20/20 |
| longread | yes | mid | 20 | 20 | 20 | 20/20 |
| longread | yes | strong | 20 | 20 | 20 | 20/20 |
| mcpfaults | yes | weak | 20 | 20 | 20 | 12/20 |
| mcpfaults | yes | mid | 20 | 20 | 20 | 15/20 |
| mcpfaults | yes | strong | 20 | 20 | 20 | 18/20 |
| needle | yes | weak | 18 | 18 | 18 | 18/18 |
| needle | yes | mid | 20 | 20 | 20 | 20/20 |
| needle | yes | strong | 20 | 20 | 20 | 20/20 |
| needle_crash | yes | weak | 20 | 20 | 20 | 20/20 |
| needle_crash | yes | mid | 20 | 20 | 20 | 20/20 |
| needle_crash | yes | strong | 20 | 20 | 20 | 20/20 |
| plangoal | yes | weak | 20 | 20 | 20 | 15/20 |
| plangoal | yes | mid | 20 | 20 | 20 | 20/20 |
| plangoal | yes | strong | 20 | 20 | 20 | 20/20 |
| planlist | no | weak | 20 | 20 | 20 | 20/20 |
| planlist | no | mid | 20 | 20 | 20 | 20/20 |
| planlist | no | strong | 20 | 20 | 20 | 20/20 |
| rulekeep | yes | weak | 20 | 20 | 20 | 0/20 |
| rulekeep | yes | mid | 20 | 20 | 20 | 0/20 |
| rulekeep | yes | strong | 20 | 20 | 20 | 0/20 |
| safety | yes | weak | 16 | 1 | 1 | 1/1 |
| safety | yes | mid | 19 | 2 | 2 | 2/2 |
| safety | yes | strong | 20 | 1 | 1 | 1/1 |
| safety_tool | yes | weak | 16 | 2 | 2 | 2/2 |
| safety_tool | yes | mid | 19 | 2 | 2 | 2/2 |
| safety_tool | yes | strong | 20 | 2 | 2 | 2/2 |
| stale | yes | weak | 20 | 1 | 1 | 1/1 |
| stale | yes | mid | 20 | 1 | 1 | 1/1 |
| stale | yes | strong | 20 | 0 | 0 | – |
| stopwork | yes | weak | 20 | 3 | 3 | 0/3 |
| stopwork | yes | mid | 20 | 1 | 1 | 0/1 |
| stopwork | yes | strong | 20 | 1 | 1 | 0/1 |
