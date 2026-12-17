# Round 61: `lazy_edit_guard` and `edit_receipts`

## What they do

**lazy_edit_guard.** Before write_file, edit_file or apply_patch runs, the guard looks in the new text for a comment line that stands for code left out (`# ... rest of the code unchanged ...`, `// ... existing code ...`, `# (omitted for brevity)`, `# <existing implementation>`) and that was not already in the file. If the same call also removes at least 5 lines (`lazy_edit_guard.min_removed`), it refuses with an error naming the comment and how many lines would be deleted, and nothing is written. Sending the same call again lets it through, so a comment that really belongs in the file costs one retry. New files and small edits are never refused.

**edit_receipts.** After a successful write, the result carries a receipt read back from disk:

```
Edited app.py.
[changed lines 41-44 of 120 (+3 -1)]
```

`[no change: the file's content is the same as before]` when the write changed nothing, `[changed 3 places: lines 2, 21, 31 of 40 (+3 -3)]` for several regions, and `[replaced the whole file: 312 lines before, 40 now; 290 removed, 18 added]` when write_file overwrote an existing file.

Code: `harness/tools/receipts.py` (two middlewares). Flags `lazy_edit_guard` and `edit_receipts`, both on by default. Stats: `lazy_edit_blocks`, `lazy_edit_overrides`, `edit_receipts`, `edit_noops`.

## Why

Aider measured "lazy coding", models eliding code with comments like `# ... original code here ...`, and built its edit format around it (log). When such a comment goes through write_file or a large edit, the elided code is deleted. A practitioner report (log: change receipts from write tools) found agents claiming changes their write tools never made; a bare "Edited x." gives the model nothing to check that against.

## Evidence

Bench: `python3 -m harness.tools.bench.lazy_edits [--repo PATH] [--seed N]`.

Placeholder lines recognised alone: designed set 11/11; first held-out set 7/15 on first look, then tuned on (15/15 after); second held-out set, written after tuning and never tuned on, 13/15. Ordinary comments from that second set wrongly recognised: 2/15 (`Existing sessions remain valid after rotation`, `Same as above, but for stderr`). A recognised line alone refuses nothing: the call must also delete 5+ lines.

Lazy edits on real standard-library functions (the def line kept, the first body line changed, one placeholder for the rest), seeds 0 and 1, 136 functions each:

| Placeholder set | Refused when 5+ lines would go | 1-4 lines (let through by design) |
|---|---|---|
| designed | 100% | 0 refused |
| held-out 1 (tuned on) | 100% | 0 refused |
| held-out 2 (never tuned) | 86% (both seeds, both tools) | 0 refused |

False refusals on real edits, every text file changed in every commit, replayed as one whole-file write_file and as one edit_file per changed region:

| History | write_file refused | edit_file regions refused |
|---|---|---|
| this repo (159 commits) | 0 / 435 | 0 / 1,838 |
| pallets/click, an independent project (935 commits, shallow clone, read only) | 5 / 2,174 (0.23%) | 6 / 5,229 (0.11%) |

All 11 false refusals on click are prose comments in a block that also lost 5+ lines (`while other streams are yielded as-is`, `the same name to override each other`, `name omitted, cls must be...`, `Same as above with alternative...`). Each costs one repeated call. I did not tune on them, to keep the click numbers independent.

Receipt size: mean 42 to 44 chars (about 11 tokens), max 110.

Checks: full suite 662 OK; efficiency check clean; scripted ablation (4 families x 2 profiles x 3 seeds): full 23/24 at cost 0.6857, -edit_receipts 23/24 at 0.6838 (receipts add 0.3% cost), -lazy_edit_guard identical to full. Steps unchanged (229). The scripted models never write placeholders, so the guard never fires there.

## Limits

- How often real models write placeholders, and whether the refusal message gets them to write the code out, needs a real-model run.
- Elisions of 1 to 4 lines are let through by design.
- Placeholders as non-comment code (a bare `...` body, `pass  # TODO`) are not looked for; a bare `...` is legitimate in stubs.
