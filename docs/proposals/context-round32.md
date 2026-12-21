# Context round 32: clear only when it pays (batched clearing, scoped)

Lead's round 17 ask: batched_clearing was taken out because it cost 2 to 8% on eight families and saved money
only on checklist (+5% when off). Bring it back scoped to the checklist case.

## Why a fixed threshold misfires
batched_clearing skips any clear or eviction that frees under 4k tokens. On checklist the context is long and each
clear rewrites a big cached history, so skipping small clears saves money. On needle, benchreport and plangoal
the skipped clears leave large outputs in context, which the agent then re-reads at every turn (and, for the weak
model, misses facts in), so cost goes up.

## The rule: `cost_aware_clearing` (context flag, off)
A clear changes the history from the first cleared result on, so the next request writes that suffix again
(1.25x) instead of reading it from cache (0.1x). Every later request reads the freed tokens less (0.1x each).
So clear when `freed x 0.1 x turns > suffix x 1.15`, with
- `context.clear_horizon` = 25 turns. A first version took turns left from the step budget; on plangoal (several
  short sessions) that read "no turns left" at the end of each session, skipped evictions, and the weak model
  ran out of steps (+7.6% cost, 2 losses on tuning seeds). A fixed horizon fixed it.
- `context.clear_pressure_frac` = 0.5: past half the window every clear is made, as without the flag. 0.45 to 1.0
  measured the same; 0.3 lost the checklist saving.
- `context.cost_gate_evictions` = true. All of the effect comes from evictions: with only age-based clearing
  gated, nothing changed in any family.
Tests: tests/test_cost_aware_clearing.py (6).

## Results (simulated, all 21 families, 3 profiles)
Fresh seeds 300-319 (n=1,260 per config), cost vs the current preset (batched off), W/L on success:

| family | batched_clearing | cost_aware_clearing |
|---|---|---|
| checklist | -4.2% | -4.2% |
| rulekeep | +3.1% (5/2) | -3.6% (1/0) |
| safety | -1.6% | -1.6% |
| bugfix_hard | -1.0% | -1.3% |
| longread | +2.5% (1/1) | -0.7% |
| needle | +6.1% | -0.5% |
| needle_crash | +5.2% | -0.4% |
| benchreport | +7.8% (3/3) | +0.1% |
| benchreport_bp | +7.7% (3/3) | -0.0% |
| plangoal | +6.4% (1/2) | +0.0% |
| planlist | +2.0% | +0.0% |
| total | +3.0% (13/11) | -1.2% (1/0) |

Other families: no change for either. Tuning seeds 0-9 agree (cost-aware -1.4% on the ten families it touches,
checklist -4.1%).

Gate recommended+cost_aware_clearing vs recommended: PASS, success +0.0%, cost +0% [-0%, +1%], look 2,
144 episodes (the gate's families rarely clear).

## Proposal
Turn `cost_aware_clearing` on in place of batched_clearing. It keeps the whole checklist saving, saves 3.6% on
rulekeep, and is no dearer on any family. The cache prices are the API's own ratios, so the rule should carry to a
real model; the horizon is the one guess, and a live cost check can be added to C6 at no extra episodes.

Results: `/mnt/project-files/agent-harness-results/context-round32/`.
