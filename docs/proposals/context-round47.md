# Context round 47: a skills task, and what clearing does to a loaded skill

Follows round 46 (no family supplied skills) and the lead's round 31/32 candidates (skill modes priced with the
cache ledger; a near-duplicate skill variant).

## The task: skillproc (evals/tasks/longread.py, SkillProcTask; proposed for the suite)
Five skills are installed (service-migration, -backup, -retire, -audit, -rename), each with its own migration
code and port offset. The agent migrates 14 services: read services/svc_NN.cfg (about 2.3k tokens, PORT near
the top), write migrated/svc_NN.cfg with the service-migration code and the port plus its offset. A verifier
lists services not yet migrated. Oracle assumptions (stated for a live run to test): it loads the skill once;
if the skill's parameters are no longer in context it loads it again with probability 0.5, otherwise writes
from memory with the offset wrong. Presence, not rot, decides what it sees, so the task isolates what the
harness keeps. The near-duplicate variant is not built: how a model picks between near-identical descriptions
is the very thing a simulator would have to assume.

## What happens in the preset
load_skill counts as exploration, so once the agent writes the first migrated file (which names the skill's
code), episode eviction evicts the skill body, and age-based clearing clears it too. Each later service then
needs a reload or is written from memory.

## Results (3 profiles; cost is billed cost with cache prices)
| config | seeds 1400-1409 | held out 1500-1529 | per solved task (held out) |
|---|---|---|---|
| preset (progressive) | 9/30 | 15/90 | $2.06 |
| preset, skills inline | 30/30 | 90/90 | $0.367 |
| preset + context.clear_skip_tools=load_skill | 27/30 | 84/90 | $0.354 |

Held out, keeping loaded skills: 84 vs 15 solved, skill loads 225 -> 100, from memory 149 -> 6; cost per run
$0.344 -> $0.330. The 6 left are runs where the simulated model's first load came back as an error (a perturbed
call) and it then wrote one service from memory; inline never loads. Inline costs 11% more per run
(five bodies in the system prompt every turn) and solves all 90, so per solved task the two are within 4%.

Main gate, `recommended` vs `recommended|context.clear_skip_tools=load_skill`: PASS, identical (28.7 steps,
$0.1828 per solved task): no suite family has skills.

## Proposal
1. Preset: `context.clear_skip_tools=load_skill` (RECOMMENDED_SETTINGS; lead's call). A loaded skill is
   instructions for the rest of the task; clearing it lost 75 of 90 held-out runs here.
2. ws/evals: register skillproc as an extra family, so skill modes and skill clearing are covered by the gate.
3. Live arm: the reload-vs-memory probability is the assumption that drives the size of the effect.
