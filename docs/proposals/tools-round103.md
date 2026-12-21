# Tools round 103: file saves that fail halfway (`atomic_writes`)

## Problem
write_file, edit_file and apply_patch saved with a plain truncate-and-write. If the save fails partway, the file is left cut off: the old content is gone and the new content is incomplete. That happens on a full disk, and it can also happen if the process is killed between the truncate and the write. The PromptCrash study in the ideas log (Purdue/UCSD) traced 82 of 147 file-related crash bugs in two agent CLIs to saves done by plain writes or scripts. Their built-in atomic edits caused none.

## Change (harness/tools/fs.py)
With the flag on (default), the file tools save in five steps:
1. write to a temporary file beside the target;
2. flush it to disk;
3. copy the file's permissions;
4. rename it into place;
5. flush the directory.

The outcome is either the old file or the new one, never a cut-off file. A failed save returns "Edit NOT applied ... the file is unchanged" to the model instead of a raw error. Three cases keep their old behaviour:
- **Hard links:** a file with hard links is still written in place, so the links stay shared.
- **Symlinks:** a symlink is written through to its target, as before.
- **Temporary files left by a killed save** are cleared on the next save of that file, once they are over a minute old.

## Evidence
Bench `harness/tools/bench/atomic_writes.py` calls the real write_file tool in child processes.

| Test | Flag off | Flag on |
|---|---|---|
| Full disk: a 1 MB tmpfs in a user namespace, a 300 KB file, a 2 MB rewrite | File left at 1,048,576 bytes of new content (old file lost); the call returned no clear error | Old 300 KB file intact; the model is told the edit was not applied and why |
| Killed mid-write: a 40 MB rewrite killed by SIGKILL at a random point over the 0.6 to 0.8 s the call takes (30 trials) | 0 corrupt | 0 corrupt |
| Permissions, hard links, symlinks | Same as before | Same as before |

- **Killed mid-write:** the write itself is one fast system call, so the truncate-to-write window was never hit in 30 trials. With the flag on, 1 temporary file was left in 30 trials; the cleanup step above now clears those.
- **Cost:** 0.46 ms per small save versus 0.11 ms plain, measured in /tmp. Most of the difference is the fsync.
- **Evals and suite:** 18-family ablation, 3 profiles x 3 seeds: full 138/162, cost 25.273, 3,613 steps, identical without the flag. Suite 1,033 OK (1 skipped); efficiency check clean.

## Limits
- bash commands still write however they like. A script that saves with a plain write is outside the tool layer, and PromptCrash's "atomic shell writes" fix would need a wrapper the model opts into.
- A temporary file left by a killed save stays until the next save of that file.
- Ownership is not copied. The harness writes as the same user, so this only matters for files owned by someone else that the user can still write.
