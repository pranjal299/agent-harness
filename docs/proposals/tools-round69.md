# Tools round 69: undo for bash changes (`edit_undo_shell`)

## The problem
Round 68's undo_edit covers only write_file, edit_file and apply_patch. Bash is where the bigger mistakes
happen: a sed over many files, an `rm -rf` of the wrong directory, `grep x F > F` (the shell empties F before
grep reads it), `git checkout -- .` that throws away uncommitted work. The ways back are weak: the inverse
command often does not exist or is lossy, `git checkout` restores the last commit and so loses the agent's
uncommitted work, and retyping needs every changed file's text in context. Gemini CLI takes a shadow git
checkpoint before each file-changing tool call for /restore (ideas log, no numbers).

## What it does
Flag `edit_undo_shell` (default on; works through the edit_undo middleware, so it needs `edit_undo`).
- Before each bash or run_code call the middleware snapshots the workspace into a private git store in
  `.harness/shadow` (GIT_DIR there, GIT_WORK_TREE the workspace, own index file per agent so parallel
  sub-agents do not share an index lock, user and system git config and hooks not read). It snapshots again
  after the call; when the trees differ it records the command and the files added, changed or deleted.
- `undo_edit()` with no path puts those files back as they were before the last command (`steps=N`: the last N
  commands): changed and deleted files get their earlier bytes and mode (symlinks too), files the command
  created are deleted with directories it made only for them. Files the command did not touch stay as they
  are, and so do file-tool edits. It refuses when a touched file changed after the command (unless
  force=true) and says which.
- A command that failed (non-zero exit) or deleted a file gets one line: "This command deleted X; undo_edit()
  with no path reverses its file changes." Clean successful commands get nothing.
- The tool schema changes only when the flag is on: `path` becomes optional and the description's "Not for
  bash changes." becomes "Leave out path to undo the file changes of your last bash command." Still listed
  from the start, so the tool list never changes mid-run.
- Skipped: .harness/, __pycache__/, *.pyc, node_modules/, .venv/, nested .git. The workspace's own .git is
  never read or written. If git is missing or a snapshot fails or takes longer than
  `edit_undo.shell_timeout_s` (10 s), snapshots stop for the run and `stats.edit_undo_shell_off` says why.
- Limits: a background job that keeps writing after its call returns is recorded only as far as the call saw
  it. Params: `edit_undo.shell_depth` (20 commands), `edit_undo.shell_timeout_s`.
- Stats: edit_undo_snapshots, edit_undo_snapshot_ms, edit_undos_shell, edit_undo_offers.

Code: harness/tools/undo.py (Shadow class, EditUndo). Tests: tests/test_tools_undo_shell.py (11).

## Bench: harness/tools/bench/shell_undo.py
Each scenario copies a real repository's tracked files into a fresh workspace, commits them, adds a little
uncommitted work to three .py files, runs one mistaken command of eight kinds, then tries each way back on a
copy and checks every file byte for byte. 4 variants per kind, two repositories (click at 656c391, 179 files;
this repo, 355 files). Exact restores and model output characters per way back:

| Way back | click | this repo | chars |
|---|---|---|---|
| inverse command (none exists for rm, truncate, checkout) | 40.6% | 50.0% | ~43 |
| git checkout + clean of new files | 71.9% | 84.4% | 162 / 466 |
| retype every changed file | 100%* | 100%* | 39,805 / 62,636 |
| undo_edit() | 100% | 100% | 11 |

*only if every changed file's earlier text is still in context; for rm_dir and `git checkout -- .` that is
files the model may never have read (up to 417k chars for one rm -rf).

By kind: `git checkout -- .` is lost by every way but undo and retype (0/8 for checkout and inverse); checkout
gets rm_dir wrong in 3/8 and sed, truncate and retab in 1 of 4 each on click because the files held uncommitted work.

Cost per bash call: median 9.1 / 9.6 ms, p95 12.9 / 12.6 ms; first snapshot of a run median 61 / 80 ms (a
network file system first pass was 1.3 s; later passes 21 ms).

## Ablation
6 families x 2 profiles x 3 seeds: full 35/36 at cost 4.6760, -edit_undo_shell 35/36 at 4.6727 (+0.07%,
the longer tool description), 703 steps each. Scripted models never undo, so the ablation shows only the
cost; the gain is in the bench above.

## Notes for the lead
- No core file changed. The extra schema text is about 40 characters over round 68's.
- If edit_undo goes to RECOMMENDED_OFF, this flag goes with it (it has no effect without edit_undo).
