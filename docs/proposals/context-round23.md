# ws/context round 23: model-chosen memory (`memory_consolidate`, off)

Lead's pick for round 8: layered memory where the model judges what to keep (Anthropic, components of agent
memory; Letta sleep-time agents), on the multi-session family. The source's ablation says a fixed rule for
what to record cut the gain.

## What it does
With `memory_folder`, `memory_consolidate` adds one offline model call after each session (`on_end`, so no
latency in the loop and no change to a live session's cached prefix). The call gets the old `lessons.md` and
a transcript of the session (tool calls and the first 400 characters of each result, newest kept within
6k tokens; memory tool calls left out) and writes the new `lessons.md`. The model's first line stays the
index line; the harness adds a line saying the file may be stale. A reply that looks like a secret is not
saved. The call's tokens count in the run's cost.

Not built: a raw-transcript layer in the folder (the simulated model never reads it, so it would only add an
index line) and rewriting the model's own files (the harness owns only `lessons.md`).

## Eval: orgrelease series (4 sessions, new repo each, channel changes in session 4), 40 seeds
Cost per series vs memory folder alone (all configs 100% success):

| profile | folder alone | + journal (fixed rule) | + consolidate | + consolidate, lean input |
|---|---|---|---|---|
| weak steps / cost | 36.9 / $0.207 | 34.9 / $0.193 (-7%) | 33.2 / $0.203 (-2%) | 33.2 / $0.200 (-3%) |
| mid | 30.6 / $0.178 | 29.1 / $0.169 (-5%) | 27.3 / $0.175 (-2%) | 27.3 / $0.172 (-3%) |
| strong | 26.8 / $0.156 | 26.7 / $0.157 (+0%) | 25.9 / $0.170 (+9%) | 25.9 / $0.168 (+8%) |

Consolidation cuts the most steps (weak and mid -10 to -11% vs folder alone), but the extra call is uncached
input plus written output, and these sessions are cheap (3 to 14 steps), so the fixed journal rule is cheaper.
The simulated summarizer is the compaction model (`simmodel._compact`, same per-profile drop rates); the only
lesson in this series is one command, which the journal rule records exactly. So the sim cannot show the
source's point (lessons that are not commands); that needs a real model.

## Decision
Off, listed in RECOMMENDED_OFF. Keep `memory_journal` as the cheaper harness-side backup when memory_folder is
on. A live check would run the series with a real model and a task whose lesson is not a command; that is a
paid run and needs Pranjal's yes.

Results: agent-harness-results/context-round23/.
