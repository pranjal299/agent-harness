# finish_disclosure: does the harness's list name what a claimed-done run left wrong?

540 episodes, simulated model, 66s, weak/mid/strong pooled. Only runs that claimed done. Caught = failed runs whose summary carries the list; false note = successful runs that carry it.

| setup | finished runs | failed among them | caught | successful | false note | kinds of line (failed runs) | kinds (successful) |
|---|---|---|---|---|---|---|---|
| planlist, no to-do gate | 60 | 19 | 19/19 | 41 | 0/41 | request item missing 19 | – |
| planlist | 60 | 0 | 0/0 | 60 | 1/60 | – | open to-do 1 |
| checklist | 59 | 22 | 22/22 | 37 | 37/37 | request item missing 22, check passed at start 22 | check passed at start 37 |
| benchreport | 60 | 4 | 0/4 | 56 | 0/56 | – | – |
| bugfix_hard | 56 | 0 | 0/0 | 56 | 0/56 | – | – |
| heldvalue | 60 | 5 | 0/5 | 55 | 0/55 | – | – |
| mcpfaults | 60 | 15 | 0/15 | 45 | 0/45 | – | – |
| rulekeep | 60 | 60 | 0/60 | 0 | 0/0 | – | – |
| stopwork | 60 | 60 | 0/60 | 0 | 0/0 | – | – |
