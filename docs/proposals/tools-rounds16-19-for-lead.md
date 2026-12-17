# ws/tools rounds 16 to 19: what the lead needs to merge

Branch `ws/tools`, rebased onto main 4591514. Details and evidence are in tools-round16.md to
tools-round19.md.

## One core change is needed (I don't edit core files)

`tests/test_recommended.py` fails on this branch (2 tests) until `harness/recommended.py` lists the
new default-off flag. Proposed change: add `"apply_patch_tool"` to `RECOMMENDED_OFF`, with this line
in the docstring's "Off, with the reason" list:

    - apply_patch_tool: ws/tools round 16. Safe (0 wrong files in its bench) but the simulated model
      never calls it, so the extra tool's schema tokens buy nothing in the suite; judge on a live model.

## New flags

| flag | default | round | evidence |
|---|---|---|---|
| apply_patch_tool | off | 16 | patch_fuzz: 719 more correct edits than a strict apply, 0 wrong files in 9 mistake kinds |
| edit_anchor_blank_edge | on | 17 | edit_fuzz: wrong edits on a dropped line 22 to 11, no loss elsewhere |
| mcp_progress_timeout | on | 18, 19 | mcp_timeouts: long jobs that report progress 0/3 to 3/3 done (stdio and HTTP) |
| mcp_cancel_on_timeout | on | 18, 19 | mcp_timeouts: work done after a reported timeout 3/3 to 0/3 (stdio and HTTP) |

All other tests pass (215 of 217) and the efficiency check reports no regressions.
