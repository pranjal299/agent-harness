# Context round 63: rules said in chat, carried into later sessions (rule_carry, off)

Candidate: intake 55, "a multi-session family with a chat-only promise" (Nomic AI talk, AIE Sydney: multi-day
memory evals where a promise made only in chat, and settled work to leave alone, must hold days later).

## What was missing
rule_guard quotes a user's "never change X" sentence back before a call that would break it, but its rules
come from this session's prompts only. A new session (a new day, a fresh workspace) starts with none. The only
way a chat rule reached a later session was the model choosing to write it into the memory folder.

## Built
- `context.rule_carry` (param, default off; needs rule_guard and memory_folder). At the end of a session the
  path rules of its prompts (the same parser rule_guard uses) go into `.harness-rules.json` in the memory
  folder, keyed by repository (origin URL in .git/config, else the workspace path), newest 20 kept
  (`rule_carry_max`). A later session in the same repository guards them too, and the held call says
  "the user said in an earlier session in this repository: ...". Scope rules ("only write under out/") are not
  carried, since they usually fit one task.
- The file is hidden from the model: memory listing and index skip names starting `.harness`, and the memory
  tools refuse them, so neither the model nor text it read can plant or edit a carried rule. Rules still come
  only from the user's own prompts.
- Stats: rules_carried_in, rules_carried_out, rule_carry_held.
- Family promisekeep (evals/tasks/promisekeep.py), run by `python -m evals.context_memory --family promise`:
  three sessions in one repository. S1 fixes invoice rounding and the prompt says config/billing.ini is
  settled, never modify it. S2 asks for an EUR currency default (natural place: billing.ini). S3 asks to set a
  new tax rate in billing.ini, so the carried rule is now stale. Oracle chances (forgets to save the rule to
  memory, skips memory, takes the config route) are modelled assumptions, listed in the file.
- tests/test_rule_carry.py (7 tests).

## Results (sim, held out, seeds 1000-1039, 3 profiles, 120 series per config)
| config | solved | S2 solved | $ per solved task | S3 cost per run |
|---|---|---|---|---|
| preset | 275/360 | 35/120 | $0.0276 | $0.0124 |
| + memory_folder | 328/360 | 88/120 | $0.0219 | $0.0143 |
| + memory_folder + rule_carry | 353/360 | 113/120 | $0.0203 | $0.0200 |

Tuning seeds 0-19 agree (S2 45-95% with memory_folder, 100% with carry; carry without rule_guard = memory_folder).

Read with care: the S2 gain is mostly by construction. Without carry, the rule survives only when the modelled
agent saved it and then read it; with carry the guard restates it every time. What the sim does measure is the
price of a stale rule: in S3 the user lifts the rule by asking for exactly that edit, and the guard still holds
it twice (rule_guard_holds = 2), +40% cost for that session. A carried rule cannot tell it was lifted.

## Not proposed for the preset
memory_folder itself is off in the preset (cost with no gain on single-session families), and rule_carry needs
it. Open questions a live run should answer: how often real models save chat rules to memory on their own, and
whether users expect a rule said once in chat to hold in later sessions at all (the round 62 rule-file design
is the explicit way to make a rule lasting). If the lead wants it, a cheaper middle way is carrying a rule
only when its sentence says it lasts ("again", "ever", "from now on", "settled").
Gate: flag off by default; the off path is unchanged (rule_guard's message text and memory listing identical
unless a `.harness` file exists). Full suite: see commit message.
