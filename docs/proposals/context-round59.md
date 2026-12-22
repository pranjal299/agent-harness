# Context round 59: triage of intake 46's three ws/context candidates (docs only)

1. Per-block context dashboard plus model-chosen archiving with exact recovery by handle (VISTA, arXiv
   2606.30005, no run counts). Covered in parts: status_footer gives the model a numbers-only context meter (off;
   the simulator cannot value it, live arm since round 17), archive_cleared saves cleared outputs to files the
   agent can read back by path (on), and the read ledger lists what was read. Model-chosen archiving is a
   model-called context tool; it waits on a live model like the compaction-tool candidates (SelfCompact, NOOA).
2. A done-lookups line so the agent writes instead of re-checking (arXiv 2612.34054, scripted prefixes). After a
   compaction the read ledger already says which files were read and that their facts are in the summary or the
   notes. Within a turn, re-checking is what heldvalue rewards (the value changed), and held_value_check already
   says when a re-check is needed. A blanket "already done" line would argue against exactly those re-reads, so not
   without a family where re-checks are pure waste; the round 54 path stat can find one.
3. Flag two loaded skills with the same job (SkillClash, arXiv 2610.25064: rule-following ~95% to ~61%).
   skill_trace already records skills_loaded per run; a near-duplicate pair needs a family with two similar
   skills, which round 47 left out because how a simulated model chooses between them is an assumption. Over
   seeds 2600-2619 no run loaded more than one skill. Parked until a live run or such a family.

No code this round.
