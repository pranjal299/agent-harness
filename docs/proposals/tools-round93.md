# Tools round 93: the harness's state files are the harness's

**Flag:** `harness_state_guard` (on by default). **Files:** harness/tools/stateguard.py,
harness/tools/sandbox.py (read-only binds for the state files), harness/tools/experience.py (note text
rebuilt from keys), harness/tools/bench/state_guard.py, tests/test_tools_state_guard.py.

## Why

Files under .harness/ are read back later and trusted: the checkpoint a run resumes from, the effect
ledger (what was already sent), MCP tool pins (round 86), experience notes (round 87), MCP task ids, logs.
The model can write the workspace with its file tools and bash, so injected text or code it runs could mark
a send as confirmed, hide a changed MCP tool, or edit the checkpoint a resumed run trusts. The ideas log has
the same pattern elsewhere: sandboxed code writing the agent's own config that loads at next start
(Cymulate, CVE-2026-25725) and leftover files acting later (Pillar). Writing this round also found a hole
in round 87: the note sentence was read from the file, so a planted sentence went straight into a tool
description.

## What changed

- File tools refuse the state files ("Blocked by tool policy"); .harness/NOTES.md and other files under
  .harness/ stay writable.
- Bash inside the OS sandbox sees each existing state file read-only (bind mounts).
- Bash without the sandbox: the state files are copied before and compared after; changes are put back
  and the result says so.
- Experience notes are rebuilt from their keys (template text, schema type), and malformed keys dropped.

## Results

Tampering routes (write_file, edit_file, bash append, bash delete, sandboxed bash, sandboxed python):

| | state files changed | benign .harness writes worked | planted note text in a tool description |
|---|---|---|---|
| round 87 code, guard off | 6/6 | 3/3 | yes |
| this round, guard off | 6/6 | 3/3 | no (text is rebuilt from keys regardless) |
| this round, guard on | 0/6 | 3/3 | no |

18-family evals identical with and without (138/162, 25.273, 3613); the guard never fired. Suite 977 OK;
efficiency check clean.

Limits: a state file that does not exist yet can be created by sandboxed bash before the harness writes it
(without the sandbox the put-back catches it); reads are not blocked; code mode is not covered by the
put-back (its tool calls write the ledger legitimately).

## For the lead

checkpoint.json is yours (agent.py). The guard protects it from model tools; consider also checking on
resume that the checkpoint's last messages match what the harness itself wrote (a hash kept outside the
workspace).
