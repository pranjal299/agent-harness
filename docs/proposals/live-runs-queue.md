# Queued real-model runs

No paid run starts without Pranjal's yes for that specific run. Each entry gives the question it answers, the exact
scope and a spend cap. Costs use `Usage.cost()` at $3/$15 per M tokens (input/output) with cache pricing; the simulated
oracle needs $0.2-0.5 per episode on these tasks, and real models get twice the step budget, so the estimate is
up to $1 per episode. Other workstreams can add their own sections.

## Prerequisites

1. Done on main (8d3ebbf): `evals/run_live.py --max-cost USD` is required for a paid run.
2. Done on ws/context: `benchreport` and `benchreport_bp` are in `evals/suite.py` FAMILIES.
3. Done on ws/context: `config_by_name` takes modifiers after `|`: `+flag`, `-flag`, `field=value`,
   `area.param=value`, applied in order (tests/test_suite_config_names.py).

## Context workstream

### C1 (priority 1): does evicting only used reads hold on a real model? (context-round9.md)
- Question: the sim gain (+20 to +75 points on benchreport, -16 to -20% cost) rests on the sim's malformed-note rate.
  A real model's note habits and identifier overlap decide whether it carries over.
- Scope: model = the lead's default live model; families `benchreport,longread,needle`; configs
  full, eviction (use, branch default), eviction with the plain rule, clear trigger 50k; 5 seeds. 60 episodes.
  Dry run checked (prints 60 episodes, calls nothing):

  ```
  python -m evals.run_live --model <model> --families benchreport,longread,needle --seeds 5 --max-cost 60 \
    --configs "full,full|+episode_eviction,full|+episode_eviction|context.evict_requires_use=false,full|clear_trigger_tokens=50000"
  ```
- Spend cap: **$60** (`--max-cost 60`). Stop early if `full` and both eviction arms are all 5/5 on every family,
  since then there is nothing left to separate.
- Decision it feeds: turn `episode_eviction` on by default with `evict_requires_use` (and `evict_common_min`, context-round10.md), or raise the clear trigger to 50k. Compare the `evict_by_path` / `evict_by_ident` / `evict_by_no_ids` stats in the run output to see how evictions were justified.

### C2 (priority 2): discard instead of summarize (context-round8.md)
- Question: `context_reset` helped the one weak case where compaction ran (25 to 35% success). Needs a small-window
  model where compaction actually fires.
- Scope: a model with a 64k window, or the window capped at 64k; family `longread`; configs
  `full|context_window=64000|clear_trigger_tokens=100000|-clear_before_compact` with and without `|+context_reset`;
  5 seeds. 10 episodes.
- Spend cap: **$15**.

### C4 (priority 2): how much does throwing away reasoning cost? (context-round14.md)
- Question: on a preserved-thinking model, our recommended preset invalidates the thinking of ~51% of turns
  (sim count). Does that cost successes, and does a 60k clearing trigger or provider-side clearing win it back?
- Needs first: done on main in b733ae5 (the adapter keeps thinking blocks and replays them only while the prefix is
  unchanged, with a `drop_block` audit mode). Still missing: an adapter switch that replays no earlier thinking,
  for the "thinking dropped" baseline arm. Without it, run the other three arms and compare against the
  append-only arm.
- Scope: model = the lead's default live model (Opus 5.5 is billed at $4/$20 per M, above `Usage.cost()`'s
  $3/$15); families `longread,benchreport,checklist`; configs: recommended with thinking dropped (today),
  recommended with thinking replayed, `recommended|clear_trigger_tokens=60000|context.clear_at_least=12000`,
  `recommended|-episode_eviction|-clear_old_tool_results`; 5 seeds. 60 episodes.
- Spend cap: **$60**. Log `input_transformations` on every response; any `thinking_dropped` entry the harness did
  not expect is a bug in item 2, so stop and report.
- Decision it feeds: a model-specific clearing profile for preserved-thinking models, and whether to move
  clearing to the provider side.

### C5 (priority 3): does a status footer help? (context-round17.md)
- Question: Freehand reports gains from a numbers-only status line (turn, context used, cost). Our `status_footer`
  is append-only and costs about 2% more in the sim, which cannot value it.
- Scope: the lead's default live model; families `longread,benchreport,checklist`; configs `recommended` and
  `recommended|+status_footer`; 5 seeds. 30 episodes.
- Spend cap: **$30**. Report pass rate and cost per solved task.
- Decision it feeds: whether `status_footer` goes into the recommended preset.

### C3 (priority 3): structured compaction summary (context-round6.md)
- Question: does a goal / progress / remaining / files / failing-tests summary template beat the free-form one? The sim
  ignores the summary prompt, so only a real model can answer.
- Not ready: the template is not written yet. Will add scope and cap when it is.
