# Evals round 33: clear_keep_last under tight context windows

Simulated runs only (SimModel weak, mid and strong). No real model was called. Baseline is today's main (the preset
already keeps loaded skills from clearing).

## Question
Round 32 found that clear_keep_last=4 stubs the change files the skills task needs (2% success; 43-47% at 20) and that
keep_last=20 moves no other family at the default 200k window. The open question: does keeping more results hurt
when context is tight, where clearing is what keeps a run inside the window?

## Runs
All 25 families, keep_last 4 / 8 / 20, at a 64k window and at a 32k window (clearing trigger lowered to 15k so it
fires before compaction). Seeds 0-19 x 3 profiles = 60 runs a cell, 9,000 runs. Families that moved were rerun on
seeds 100-119 (2,520 runs). Data: evals/data/keep_last_pressure_seeds_0-19.md and _100-119.md.

## Results
- Success: keep_last=20 lowers success on no family at either window, on either seed set. The only significant move is
  skillrelease, up 40-47 points at both windows.
- Cost: checklist +14-15% at 64k and +24-27% at 32k with keep_last=20 (+3% and +17% at 8). needle, needle_crash and
  rulekeep +2-6% at 32k. Everything else within 1%. skillrelease is 1-7% cheaper.
- keep_last=8 is not a useful middle step: skillrelease +3 to +7 (CI touches 0) while checklist cost rises.

## What it means
In this suite, keeping 20 results has no success downside even at a 32k window; its price is cost on checklist. The
suite's compaction keeps the facts that matter (fact_patterns), so it may hide the case where clearing is the only
thing keeping a run alive. No family here shows that case.

## Proposal (for ws/context and the lead)
- Raising clear_keep_last from 4 to 20 is supported by the simulated evidence: +40-47 points on skillrelease, no success
  loss on 24 other families at 200k, 64k and 32k windows, checklist cost +14-27%.
- The main risk is that the skillrelease gain is partly a sim artifact: sim profiles never write notes while reading. A
  short paid real-model run on skillrelease (keep_last 4 vs 20) would settle it; it needs Pranjal's yes.
