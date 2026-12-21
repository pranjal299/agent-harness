# Context round 46: skill loading priced by what the cache bills

Lead round 31 candidate (Skill Blocks, arXiv 2608.14943): report skill modes by cache-weighted input, not raw tokens.

## Can the suite measure it? Not yet
No suite or extra family supplies skills (every task's skills() is empty), and SimModel never calls load_skill.
So `skills_mode` inline vs progressive changes nothing in any eval today. ws/evals: a skills family is needed
(several skills listed, one needed, a procedure whose later steps the model must still follow several turns
after loading), so both loading mode and what clearing does to a loaded skill can be measured.

## Priced by hand (context-round46/price.py)
One skill used of N, body B, 60-token descriptions, 30 turns, loaded at turn 3 with 15k tokens of context
(the extra turn that calls load_skill re-reads it):

| N | B | raw tokens, progressive vs inline | billed, progressive vs inline |
|---|---|---|---|
| 1 | 2,000 | +18% | +14% |
| 1 | 5,000 | +1% | +1% |
| 5 | 2,000 | -74% | -75% |
| 20 | 5,000 | -94% | -94% |

In this harness both modes keep skills in the cached prefix (inline in the system prompt; progressive as an
appended tool result, so a load never breaks the cache), so cache weighting moves the comparison only a few points.
Progressive wins from two skills up; with one skill inline is as cheap or cheaper. The cache-weighted view
matters where a load or a later edit breaks the prefix, which is the next point.

## What clearing does to a loaded skill
load_skill is in EXPLORE, so episode_eviction (on in the preset) evicts a skill body once any action follows it,
and age-based clearing clears it too. The model then has the skill's name but not its steps for the rest of the
task, and the eviction re-writes the history after it. Inline skills are never cleared. A skill body is
instructions for the rest of the task, not exploration used up by one action.

Change: `context.clear_skip_tools` (round 44's age-clearing exception) now also exempts tools from eviction, and
takes semicolons so a list fits in an eval config. Default empty: no behaviour change. tests/test_clear_skip_tools.py
(3: the default evicts a loaded skill; with load_skill listed the skill stays and the reads are still evicted).

## Proposal
Set `context.clear_skip_tools=load_skill` in the preset once a skills family can show it; until then nothing in
the suite exercises it (gate would be identical).
