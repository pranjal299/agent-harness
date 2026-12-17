# Tools round 55: post-edit diagnostics (`edit_diagnostics`)

## What and why
IDE agents feed language-server diagnostics back after each edit, ranked, deduped and capped
(openJiuwen in the research log; Copilot and Cursor do the same). Our edit lint refuses edits
that don't parse. It can't see the next most common slip: an edit that parses but names
something that isn't there (a typo, a helper renamed at its def but not its callers, a dropped
import). Each of those costs a test run, or a failed episode for a model that never runs code.

`harness/tools/diagnostics.py` (flag `edit_diagnostics`, on by default) runs a stdlib,
flow-insensitive scope check after `edit_file`, `write_file` and `apply_patch` succeed on a
.py file, and appends a note to the tool result:

- names the edit left undefined (own scope, enclosing functions, module, builtins; class bodies
  are not visible from methods), with "did you mean" (one-edit names first, then difflib 0.8)
- only what the edit introduced: undefined-load counts are compared with the file before
- a removed definition that is still used in the file is called out as such
- removed top-level names that other workspace files import or use as `mod.name` (relative
  imports resolved; same-named modules in other packages are not matched)
- annotations are checked only where Python runs them at definition time (before 3.14, no
  `from __future__ import annotations`, never in function bodies)
- files with a star import, `exec()`/`globals()`, bare `locals()`/`vars()` or a module
  `__getattr__` are skipped whole

Nothing is refused; the edit stays applied. Extras: `edit_diagnostics.max_items` (5),
`edit_diagnostics.importers` (True), `edit_diagnostics.max_files` (2000).

## Evidence (no model)
`python -m harness.tools.bench.edit_diagnostics`: one seeded edit per real file (this repo's
harness/ and the stdlib, 547 analyzable files), 200 edits per kind.

```
corpus: 547 files (harness/ + stdlib, <=60 KB, analyzable)

edit             n    flagged  did-you-mean  edit_lint  whole-file  ms/edit  note tok
typo_use       200     100.0%          100%         0%      100.0%      3.1        35   (faulty)
typo_bind      200      99.5%           97%         0%       99.5%      4.7        46   (faulty)
rename_def     200      97.5%             -         0%       97.5%      5.3        44   (faulty)
drop_import    200     100.0%             -         0%      100.0%      3.8        41   (faulty)
rename_local   200       0.0%             -         0%        0.5%      4.7         0   (clean)
add_helper     200       0.0%             -         0%        0.0%      3.9         0   (clean)
add_import     200       0.0%             -         0%        0.0%      3.0         0   (clean)
drop_unused    200       0.0%             -         0%        1.0%      2.8         0   (clean)
cross_file      48     100.0%             -         0%           -    202.3         0   (faulty)
```

- Seeds 1 and 2 (held out; the annotation rule and one-edit suggestion were added after seed 0
  misses) give the same picture: faulty 97.0 to 100%, clean 0.0% notes in all 2,400 clean edits.
- edit_lint accepts every one of these edits (they all parse), so it catches 0%.
- The whole-file column is the naive alternative (report every undefined name in the file):
  0.5 to 1.0% false alarms on clean edits, from dynamic module names (ssl's IntEnum._convert_,
  WindowsError). Diffing against the old file removes them.
- Misses are names still bound elsewhere in scope (rename_def of a function also imported from
  a C accelerator, as in asyncio's `_leave_task`): the flow-insensitive rule treats them as
  defined, which is usually right at run time.
- On the stdlib as a whole, 3 of 454 analyzable files have any undefined-name finding, all
  dynamic; this repo's 210 files have none.
- One seed-0 "clean" drop_unused edit was flagged; it was a true positive (the dropped function
  held the only `global logcat` assignment). The bench now skips functions with `global`.
- Cost: about 3 to 5 ms per edit; the importer scan adds about 170 to 240 ms on this repo, only
  when an edit removes a top-level name.

## Episode evals
Ablation (bugfix, safety, stale, tools_catalog; mid and strong; 3 seeds): 23/24, cost 0.6838,
229 steps with and without the flag. The check ran 33 times in those episodes and never added a
note (the simulated models make no typos). The real test is a model that slips; that waits on an
API key and Pranjal's yes for a run.

## For the lead
Nothing in core changes. If the sim model ever gets a "typo" fault mode, this flag should show a
step saving on bugfix; I've proposed that to evals before (round 52, tool-sensitive families).
