# Queued real-model runs

No paid run starts without Pranjal's yes for that specific run. Each entry gives the question it answers, the exact
scope and a spend cap. Costs use `Usage.cost()` at $3/$15 per M tokens (input/output) with cache pricing; the simulated
oracle needs $0.2-0.5 per episode on these tasks, and real models get twice the step budget, so the estimate is
up to $1 per episode. Other workstreams can add their own sections.

## Prerequisites (lead / evals files)

1. `evals/run_live.py` has no spend cap. Proposed: `--max-cost USD`, checked after every episode against the running
   total, stopping the run (and still writing what it has) once the next episode could pass it.
2. `benchreport` is not in `evals/suite.py` FAMILIES yet (it lives on ws/context, `evals/tasks/benchreport.py`).
3. `config_by_name` needs a way to set the context params used below, e.g. names `+episode_eviction:plain`
   (`context.evict_requires_use=False`) and `clear@50k` (`clear_trigger_tokens=50000`).

## Context workstream

### C1 (priority 1): does evicting only used reads hold on a real model? (context-round9.md)
- Question: the sim gain (+20 to +75 points on benchreport, -16 to -20% cost) rests on the sim's malformed-note rate.
  A real model's note habits and identifier overlap decide whether it carries over.
- Scope: model = the lead's default live model; families `benchreport,longread,needle`; configs
  `full`, `+episode_eviction` (use, branch default), `+episode_eviction:plain`, `clear@50k`; 5 seeds.
  4 x 3 x 5 = 60 episodes.
- Spend cap: **$60** (`--max-cost 60`). Stop early if `full` and both eviction arms are all 5/5 on every family,
  since then there is nothing left to separate.
- Decision it feeds: turn `episode_eviction` on by default with `evict_requires_use` (and `evict_common_min`, context-round10.md), or raise the clear trigger to 50k. Compare the `evict_by_path` / `evict_by_ident` / `evict_by_no_ids` stats in the run output to see how evictions were justified.

### C2 (priority 2): discard instead of summarize (context-round8.md)
- Question: `context_reset` helped the one weak case where compaction ran (25 to 35% success). Needs a small-window
  model where compaction actually fires.
- Scope: a model with a 64k window or `max_context` capped at 64k; family `longread`;
  configs `clear@100k,-clear_before_compact` with and without `+context_reset`; 5 seeds. 10 episodes.
- Spend cap: **$15**.

### C3 (priority 3): structured compaction summary (context-round6.md)
- Question: does a goal / progress / remaining / files / failing-tests summary template beat the free-form one? The sim
  ignores the summary prompt, so only a real model can answer.
- Not ready: the template is not written yet. Will add scope and cap when it is.
