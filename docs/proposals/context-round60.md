# Context round 60: triage of intake 49's two ws/context candidates (docs only)

1. ACE (arXiv 2510.04618): an itemized playbook with helpful/harmful counters, changed by delta edits instead of a
   full rewrite, so repeated rewrites do not collapse it. Our nearest is memory_consolidate, which rewrites
   lessons.md from the transcript after each session (off in the preset; memory_folder is off too, since it only
   helps across sessions). The simulator cannot test the claim: its summarizer (SimModel's compact path, which
   consolidation uses) copies every fact it sees, so a full rewrite never collapses there, and it cannot emit
   add/edit/remove operations. A test needs SimModel support (ws/evals) or a live run over a long session series;
   round 49 already found the four-session memory series never fills the index or journal. Parked.
2. Skill dependency map in the prompt (arXiv 2610.08875, +6-11 points): a skills-order line when several load
   at once. No family loads more than one skill (round 59: max 1 over seeds 2600-2619), so the line would never
   be shown. Parked until a family needs two skills in order.

No code this round.
