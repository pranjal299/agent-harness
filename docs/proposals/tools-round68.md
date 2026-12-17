# Tools round 68: undo for file edits (`edit_undo`, tool `undo_edit`)

## The problem
A model that makes a wrong edit has three ways back, all weak:
- send the inverse edit_file (new text back to old text): impossible for a pure deletion (empty old_string),
  ambiguous when the new text also occurs elsewhere, and it needs the old text exactly, which compaction or
  observation masking may have removed from context;
- retype the whole file with write_file: output tokens the size of the file;
- `git checkout` the file: also throws away every earlier edit in the session, and needs a repository.
Gemini CLI keeps shadow checkpoints of files before each change for /restore (ideas log, no numbers). This
round gives the model that as a tool and measures how often the cheap ways fail on real edits.

## What it does
Flag `edit_undo` (default on). Before write_file, edit_file or apply_patch the middleware keeps the file's
previous text (or "did not exist"); after a successful change it pushes it onto a per-file stack (depth 20,
4 MB total, oldest dropped first). Tool `undo_edit(path, steps=1, force=false)`:
- restores the text from before the last `steps` edits, or deletes a file the harness created;
- refuses when the file changed since the harness last wrote it (bash, a formatter, someone else), unless
  force=true, so it never throws away a change it did not make;
- updates the stale-file guard so the next edit works without a re-read, and clears stale bytecode;
- says what changed back (-N +M lines) and how many earlier edits can still be undone.
An edit whose result carries a [diagnostics] or [cross-file] problem note gets one line naming the undo call.
History is saved in checkpoints (state/load_state). The effect ledger now skips tools marked `workspace_only`
(it would have refused a second undo_edit(path) as a repeat); a repeat after a crash is still safe because of
the changed-since check. Bash changes are not tracked.

The tool is listed from the start. A first version revealed it at the first edit; that changed the tool list
mid-run, broke the prompt cache and failed the context budget test (+21% cost on longread), so it was dropped.

Code: harness/tools/undo.py, ledger.py (workspace_only). Tests: tests/test_tools_undo.py, 10.

## Evidence
harness/tools/bench/edit_undo.py replays real commits: each changed .py file's diff is split into hunks, each
hunk applied as an edit_file call through an Agent (context lines added until the old text is unique, as a
careful model would), and after each edit every way back is tried; undo_edit runs for real.

| way back | harness repo: exact restore | click: exact restore | output chars per undo |
|---|---|---|---|
| inverse edit_file | 98.2% | 82.0% | 433 / 445 |
| inverse with context lines | 100% | 100% | 437 / 470 |
| retype the file | 100% | 100% | 10,985 / 60,450 |
| git checkout | 32.7% | 23.1% | ~40 |
| **undo_edit** | **100%** | **100%** | **16** |

819 edits from 150 harness commits (7 pure deletions); 1,729 edits from 300 click commits (214 pure deletions).
The plain inverse edit fails mostly on deletions; it works with context lines, but only if the model still
has the exact old text and surrounding lines, at about 27 times the output of undo_edit. Checkout is wrong
for two edits in three because it also reverts the earlier edits to the file.

Cost: the tool's schema (335 characters) is in every request. Ablation (6 families, mid and strong, 3 seeds):
full 35/36 at 4.6727 vs -edit_undo 35/36 at 4.6452 (+0.59%), same 703 steps: the scripted models never undo,
so this is pure cost here. One avoided inverse edit (~110 output tokens) pays for many requests of a mostly
cached schema, but that trade is not measured on a real model. Suite 740 OK; efficiency check clean.

## For the lead
Default on in my branch. If the recommended preset should stay lean for models that rarely backtrack, this is
a candidate for RECOMMENDED_OFF (core file; your call). A real-model check of how often models undo (with
Pranjal's yes for the spend) would settle it.
