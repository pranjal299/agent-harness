# Evals round 32: skills family (skillrelease), for the context workstream

Simulated runs only (SimModel weak, mid and strong). No real model was called.

## What the family tests
`skillrelease` (evals/tasks/skillrelease.py, registered in EXTRA_FAMILIES): write release notes from 16 change files,
following the team's release-notes skill. Eight skills are listed; the other seven are near neighbours. Only the
skill body holds the release code (header line) and the approver (sign-off line), so a run that loses the skill
gets those wrong. The grader checks the header, one line per change and the sign-off. The oracle solves it in
every mode we ran.

Calibration note: the first size (16 files x 120 lines) left the preset at 2-3% success, and so did 16 x 60.
Smaller tasks (8 or 12 files) never reach the clearing threshold, so they show no skill loss at all. The failure
is tied to the number of tool results, not their length, so the family keeps 16 files at 60 lines.

## Results (seeds 0-29 and 100-129, 90 runs a config each; paired by seed and profile, 95% CI)
Data: evals/data/skillrelease_seeds_0-29.md, skillrelease_seeds_100-129.md.

| setting | success | sign-off right | sign-off vs preset | success vs preset | cost |
|---|---|---|---|---|---|
| recommended | 2% / 2% | 56% / 54% | | | $0.26 |
| skills_mode=inline | 6% / 4% | 79% / 76% | +23 / +21 pts | +3 / +2 (CI touches 0) | +41% |
| clear_skip_tools=load_skill | 2% / 3% | 91% / 92% | +36 / +38 pts | 0 / +1 | -2% |
| -episode_eviction | same as preset | | 0 | 0 | 0 |
| -clear_old_tool_results | 47% / 43% | 73% / 76% | +18 / +21 pts | +44 / +41 pts | -3% |
| clear_keep_last=20 | 47% / 43% | 73% / 76% | +18 / +21 pts | +44 / +41 pts | -3% |
| keep_last=20 + skip load_skill | 47% / 43% | 73% / 76% | same as keep_last=20 | | -3% |

What it means:
1. Loading mode: keep progressive. Inline keeps the skill (+21-23 sign-off points) but costs 41% more per run.
   Exempting load_skill from clearing keeps it better (+36-38 points) at no cost.
2. The bigger loss is not the skill. With clear_keep_last=4, clearing stubs the change files the model needs when
   it writes the notes, so success is 2%. Keeping the last 20 results (or no clearing) lifts it to 43-47%, and it
   is cheaper, because the model re-reads less.
3. episode_eviction plays no part here.

## Does keep_last=20 hurt anything else? (all 25 families, seeds 0-19, 3 profiles)
Data: evals/data/clear_keep_last_sweep_seeds_0-19.md. Success does not move on any other family for keep_last=8,
keep_last=20 or the load_skill exemption. The only cost change: checklist +3% (keep_last=8) and +15%
(keep_last=20). The suite rarely reaches the clearing threshold, so it cannot show what clearing saves on long
runs; treat "no harm" as "no harm on these tasks".

## Proposal
- For the preset now: add load_skill to context.clear_skip_tools. Free, safe, keeps the skill.
- For ws/context to decide: raise clear_keep_last from 4 (8 is a middle step; it gives +5 on skillrelease, CI touches
  0). Before changing it, a long-run family where clearing is needed would show the other side.
- Caveat: the sim profiles never write notes while reading, so the size of the clearing loss is likely larger here
  than with a real model that writes notes as it goes. A paid real-model run would settle it; it needs Pranjal's yes.
- Anchors (round 29): skillrelease sits below the band on the preset (2%), by design of this finding. If keep_last
  rises, rerun evals/anchors.py.

## Update (round 33)
The lead adopted the first proposal on main (round 34: `context.clear_skip_tools=load_skill` in harness/recommended.py).
The tables above were run before that change, so their "recommended" row is the old preset. clear_keep_last is still 4;
round 33 (evals-round33-keep-last-pressure.md) checks it under tight context windows.
