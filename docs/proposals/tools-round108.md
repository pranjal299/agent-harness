# Tools round 108: sandbox runtime record and version gate

From the lead's intake 33 list for ws/tools ("the sandbox runtime version in run records"), after the gVisor
four-flaw escape chain in the ideas log (fixed only in newer runtime releases; suggested fix: a runtime
version gate at startup).

## What it does (harness/tools/sandbox.py, flag bash_os_sandbox, no new flag)
- `sandbox.runtime()` records what the bash sandbox runs on: backend, platform, kernel release, util-linux
  unshare version, whether user namespaces work, and the namespace limit. Strings only. It is kept in the
  OsSandbox middleware state, so every checkpoint carries it, and at ctx.sandbox_runtime.
- `bash_os_sandbox.min_kernel` / `bash_os_sandbox.min_unshare` (unset by default): with fail "closed", a runtime
  older than either refuses the call and says why; with fail "open" (default) the command still runs in the old
  sandbox, since that confines more than none, and the first result names what is too old. Stat sandbox_too_old.
- On resume, if the runtime differs from the one the session started under and bash is sandboxed in this run,
  the first bash result says so once (stat sandbox_runtime_changed). Checkpoints saved before this round have
  no record and load as before, starting a fresh one.

## Evals (harness/tools/bench/sandbox_runtime.py)
Gate: 8 cases on this machine (kernel 6.18, unshare 2.39.3), 5 with a minimum above it.

| | ran in a too-old sandbox, nothing said | same, with a note | ran with no sandbox | refused | new-enough cases sandboxed |
|---|---|---|---|---|---|
| before (no minimums read) | 5/5 | 0 | 0 | 0 | 3/3 |
| round 108 | 0/5 | 2 (fail open) | 0 | 3 (fail closed) | 3/3 |

Resume: 4 changed runtimes (kernel, unshare, user namespaces, platform) noted 4/4; same machine, a changed
kernel with the sandbox not in use, and a checkpoint with no record: 0/3 noted, 0 errors.

A first version treated a too-old runtime as unavailable, so fail open ran commands with no sandbox at all.
I changed it before committing: an old sandbox is never weaker than none.

Suite 1057 OK (1 skipped), efficiency clean, 18-family ablation full vs -bash_os_sandbox identical
(138/162, 25.273, 3613 steps).

## For the lead
- Run records: evals/runner.py could add `sandbox.runtime()` to each episode record (one call per process,
  cached), so results say which sandbox they were made under. That file is yours; I left it alone.
- The old-checkpoint fixtures on main (tests/fixtures/checkpoints) are not on ws/tools. load_state only reads
  `runtime` when present, so they should load unchanged; please run test_old_checkpoints after merging.
- Limits: the gate checks versions, not which fixes a release has; the minimums are the operator's call.
