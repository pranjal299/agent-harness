# Context round 61: a searchable raw log beside compaction (lead round 50 candidate; docs only)

Candidate (PRO-LONG, arXiv 2607.20064): keep an append-only full log the agent can grep, with no summaries;
41 vs 24 on ARC-AGI-3 against no log.

## What we already keep
- Clearing and eviction: archive_cleared (on) saves the full output of any tool that cannot simply be re-run
  (bash, catalog calls, code) to .harness/archive and leaves the path; reads, greps and listings say to re-run.
- Compaction: the read ledger lists every file read, and the round 54 stat shows read paths are never lost; the
  summary, notes and todo list carry the rest. The outputs compacted away are not saved to disk.

## The gap and why it is not built now
A compaction drops the outputs of non-rerunnable calls still in the history at that moment. Saving them through
the same archive path at compaction, and naming the archive in the rebuilt first message, would close it in a few
lines. It cannot be measured here: natural runs in the suite never compact, and the families I have worked with
recover after a forced compaction by re-reading files or re-running commands; I know of none whose answer
depends on a command output that cannot be produced again (not checked across every family). A family
whose answer sits in a one-off command output that is compacted away would show it; worth asking ws/evals for if a
live run shows models grepping such logs. Parked.
