# Context round 58: skill lift with tokens (lead round 45 candidate)

Candidate (SWE-Skills-Bench, arXiv 2603.15401): a with/without gate per skill that includes tokens; most skills
changed nothing and some cost 4x.

## Results (preset, seeds 2600-2619, 3 profiles, 60 runs per row)
| family | skills | solved | input tokens / run | cost / run | per solved task |
|---|---|---|---|---|---|
| skillproc | on demand (preset) | 58 | 618k | $0.390 | $0.403 |
| skillproc | all inline | 60 | 736k | $0.441 | $0.441 |
| skillproc | none installed | 0 | 578k | $0.375 | (none solved) |
| skillrelease | on demand (preset) | 28 | 398k | $0.258 | $0.554 |
| skillrelease | all inline | 24 | 639k | $0.371 | $0.926 |
| skillrelease | none installed | 0 | 344k | $0.234 | (none solved) |

- Both tasks need their skill (0 solved without), so here the lift is the whole task. Loading on demand costs
  6-16% more input than no skills and 16-38% less than inlining every skill.
- On demand vs inline: skillproc 2 fewer solved at 9% lower cost per solved task; skillrelease 4 more solved at
  40% lower cost per solved task. The preset's mode stands.

## Note for anyone ablating skills
`-skills` does not remove skills: with the flag off, prompts.py puts every skill body inline in the system prompt
(rows "-skills" and "skills_mode=inline" are identical, context-round58/modes-2600-2619). The "none installed" rows
above patch the task's skills() to empty. A report that reads `-skills` as "without skills" is reading inline mode.

## Per-skill token column
Each family needs one skill, so a per-skill split says the same as the table: the needed skill is the lift, the
other skills only cost tokens when inlined. A per-skill column needs a family where several skills each help a
part of the task; parked until one exists.
