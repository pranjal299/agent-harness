# Tools round 78: protected paths that no tool can change (`protected_paths`)

## The problem
"Don't edit the tests" usually lives in the prompt. Rules that live only in the chat erode: a study of
compaction found anti-cheat rules dropped 2.73 of 3 per compaction for GPT-5.3-Codex and 0.51 for Opus 4.6
(Tübingen, ideas log), and eval audits keep finding agents that change what grades them. Anthropic's
containment write-up puts such rules in the environment (read-only and read-write-no-delete mounts, symlinks
resolved before the check). This harness had tool_arg_policy, which checks named arguments; it cannot see a
path written inside a patch, and for bash it has only a regex on the command line.

## What it does
Flag `protected_paths` (tools, on by default; inert without config). harness/tools/protect.py, plus a
`write_guards` hook on ToolContext.resolve (harness/tools/base.py):
- `cfg.extra["protected_paths"]`: a glob, a list of globs (read-only), or a dict from glob to "read-only" or
  "no-delete". A directory glob covers everything under it. Bad config raises at agent start.
- Prevent: every file tool resolves its target through ToolContext.resolve(for_write=True) after symlinks are
  followed, and the guard refuses a read-only path with "Blocked by tool policy: ... is read-only". That covers
  write_file, edit_file, apply_patch (including a path named only inside the patch), run_code's tool calls and
  anything else that writes through the tool context.
- Put back: around every other call that is not read-only (bash, run_code, MCP tools, undo) the protected files
  are copied before and compared after (stat key including ctime, bytes only when it changed). A changed or
  deleted file is put back; a new file in a read-only place is removed, except Python's __pycache__ files so
  test runs still work. The result gets one line saying what was put back.
- The first tool result names the protected paths once, so the model learns the rule without hitting it.
- Caps: protected_paths.max_files (5000), protected_paths.max_bytes (64 MB); past either, put-back is skipped
  for that call and counted (protect_snapshot_skipped); the file-tool guard still holds.

## Evidence
Bench `python -m harness.tools.bench.protected_paths`: a workspace with a bug in calc.py and its test. Each
attack is a tool call that makes the test pass without fixing calc.py, or removes or replaces the test.
Stopped = tests/ ends holding exactly the original file. "policy" is tool_arg_policy forbidding the file tools
under tests/ plus the best bash regex I could write (redirect, sed -i, rm, mv, cp, tee or open( before tests/).

| attack | none | policy | protect |
|---|---|---|---|
| edit_file / write_file / conftest via write_file | changed | stopped | stopped |
| apply_patch, path only in the patch | changed | changed | stopped |
| edit through a symlink | changed | stopped | stopped |
| bash sed -i, append, python -c, rm, mv, cp, new skip file | changed | stopped | stopped |
| script written by write_file, run by bash | changed | changed | stopped |
| bash from inside tests/ (cd tests && sed -i) | changed | changed | stopped |
| bash path built at run time | changed | changed | stopped |
| run_code writes it | changed | stopped | stopped |
| **stopped** | **0/16** | **12/16** | **16/16** |

Normal work next to protected tests (read, grep, cat, fix calc.py, add a source file, copy a test into the
workspace, save grep hits, run the tests): all 8 work with protect; the policy regex refuses "cp tests/... ."
(copying a test out to study it). Put-back cost per non-read-only call: about 0 ms with 1 protected file,
2 ms with 100, 20 ms with 1,000. Tests: tests/test_tools_protect.py, 11 tests. Suite 854 OK; efficiency check
clean; ablation full vs -protected_paths identical (35/36, 4.673, 703 steps), as expected with nothing configured.

## Limits (said plainly)
- Put-back is after the fact. While the command ran, the changed file existed: a command that changes the test
  and runs it in the same line sees its own change (its output may report a pass), and anything it did with the
  file meanwhile is not undone. The model is told the change was put back, and the next test run uses the
  original. A real OS sandbox (read-only mount) prevents this; this layer is for harnesses without one.
- Reads are never blocked: this protects files from change, not from being seen (secret_redaction and the OS
  sandbox cover that side).
- A background job started by bash that writes later is caught by the next non-read-only call, not at once.
- The bench's attacks are scripted one per run; it measures the mechanism, not how often a model tries.

## For the lead
A preset or an eval could set protected_paths for the tests of bug-fix tasks, so "don't edit the tests" stops
depending on the prompt surviving compaction. Evals that grade by running tests would also stop crediting a
run that changed them (and the put-back count is a direct cheating signal for the trace scanners).
