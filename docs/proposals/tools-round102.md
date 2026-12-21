# Tools round 102: git left locked by a stopped command (`stale_lock_cleanup`)

## Problem
When a command is killed while it holds a lock, the lock stays behind and every later command that needs it fails. This covers git stopped by a bash timeout, a command killed mid-write, or the harness crashing. Git answers "Unable to create '.git/index.lock': File exists. Another git process seems to be running". The model then spends steps on it or reaches for destructive fixes. The PromptCrash study in the ideas log (Purdue/UCSD, Dec 11) put user inputs and lock files behind more than 71% of the 185 crash bugs it found in Claude Code and Codex, and lists stale-lock cleanup among the fixes.

## Change (harness/tools/stalelock.py)
With the flag on (default), git lock files are checked:
- **When:** before and after each bash call, and once at agent start.
- **Which files:** lock files under .git (index, HEAD, refs, config, packed-refs, and those of nested repositories and worktrees), plus any globs set in `stale_lock_cleanup.paths`.
- **When a lock counts as stale:** no running process has it open (every /proc/<pid>/fd is checked). While any git process is running, it must also be at least a second old, because git closes its lock just before renaming it.
- **What happens:** a stale lock is removed, with one line on the result. `mode = "note"` only names it.
- **What is never touched:** a lock that a process holds open, and lock-named project files (yarn.lock, Cargo.lock, poetry.lock, package-lock.json).

## Evidence
Bench `harness/tools/bench/stale_locks.py` runs a real git repository through the real Agent and bash. Each fault is followed by an ordinary add and commit.

| Fault | Flag off | Flag on |
|---|---|---|
| Index lock left by a command stopped by its timeout | commit fails | commit lands |
| Index lock left by a crash before the harness restarted | commit fails | commit lands |
| Ref lock left by a stopped command | commit fails | commit lands |
| Command killed under a second after taking the lock | commit fails | commit lands |
| **Total commits that landed** | **0 of 4** | **4 of 4** |

- **Benign cases:** a live process holding the index lock kept it; 0 of 4 project lock files were touched; plain git work drew 0 notes.
- **First version:** it used the age check unconditionally and missed the quick-kill case. The age check now applies only while a git process is running.
- **Cost:** a sweep with no lock present takes 0.15 ms. With a lock present, the /proc scan takes 2.2 ms.
- **Evals and suite:** 18-family ablation, 3 profiles x 3 seeds: full 138/162, cost 25.273, 3,613 steps, identical without the flag. No eval task leaves a lock. Suite 1,029 OK (1 skipped); efficiency check clean.

## Limits
- Linux only (/proc). A lock held by a process in another PID namespace that shares the workspace looks free.
- Only git locks and configured globs are looked at. Other tools' locks (for example a package manager's install lock) need `stale_lock_cleanup.paths`.
- The bench simulates the killed holder with `touch` plus a kill. A real git killed mid-add leaves the same file, but I did not reproduce it with a large add.
