# Context round 54: does a compaction keep every path read or written?

Lead round 40 candidate (Anthropic Sonnet 5.6 prompting guide: a compaction should keep every file path
verbatim with what was done there; add a path-recall stat).

## The stat (always on; no behaviour change)
Each compaction now adds to stats compaction_paths_read / _read_kept and compaction_paths_written /
_written_kept: paths of successful read_file and write/edit calls in view before it, and how many are still
named anywhere in context after it. Main gate identical to main (28.7 steps, $0.1828 per solved task).

## What it shows (one forced compaction at half the reference run, preset)
Seeds 2200-2204 and held out 2300-2314, all 24 families plus skillproc and skillrelease, 3 profiles:
- Read paths: 2002/2002 and 6028/6028 kept (compaction_read_ledger, on in the preset).
- Written paths: 249/281 and 744/848 kept. Every lost one is in skillproc (migrated/svc_NN.cfg): in other
  families the summary, notes, todo list or recent tail still names what was written.

## A written-files list (`context.ledger_writes`, default off)
The summary compaction also lists every file written or edited this session, carried across compactions like the
read ledger. Held out (2300-2314, 1,103 compacted runs): written paths 848/848 kept; skillproc cost -30.8%,
solved 43 -> 39 (W/L 1/5); no other family changes; total cost of compacted runs -3.2%.

The skillproc losses: without the list, the oracle re-migrates services whose writes it can no longer see, and
that second pass sometimes replaces an earlier write made from memory with a wrong offset. With the list it trusts
its earlier writes, wrong ones included. So the list saves the redo but loses an accidental repair. Whether a real
model rechecks a listed file before trusting it is exactly what the simulator assumes, not measures.

## Decision
Keep the stat. Leave ledger_writes off: a 31% saving on one family against 4 more failures there is not a clear
win in the simulator. Natural runs never compact, so neither affects the main gate. Worth a live arm.
tests/test_compaction_paths.py (2).
