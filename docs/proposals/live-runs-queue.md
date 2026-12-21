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

### C6 (priority 2): compaction by rule vs by summary, and the read ledger (context-round24.md, context-round25.md)
- Question: in the sim, `rule_compaction` (no summary call) cuts the forced-compaction loss from 14 to 6 points and
  `compaction_read_ledger` to 10. Both rest on how a model uses exact calls and a "files already read" line, which
  the sim can only assume. Needs compaction to fire, so cap the window.
- Scope: the lead's default live model; family `longread,needle`; configs
  `recommended|context_window=64000|compaction_trigger=0.15` with and without `|+rule_compaction`, and with
  `|+compaction_read_ledger`; 5 seeds. 30 episodes.
- Spend cap: **$35**.
- Decision it feeds: which compaction the preset uses.

### C7 (priority 2): do the user's earlier messages survive compaction? (context-round28.md)
- Question: `keep_user_messages` copies every earlier user message, verbatim, into the rebuilt first message after
  a compaction (Qwen Code; the Tübingen constraint-survival study finds chat-only rules dropped after compaction).
  In the sim it changes nothing, because the simulated model always writes the rule into its notes. A real model
  may not, so only a live run can value it.
- Scope: the lead's default live model; family `rulekeep`; configs
  `recommended|context_window=64000|compaction_trigger=0.15` with and without `|+keep_user_messages`; 10 seeds.
  20 episodes.
- Spend cap: **$20**. Report rule compliance after the second turn, pass rate and cost per solved task.
- Decision it feeds: whether `keep_user_messages` goes into the recommended preset.

### C8 (priority 2): does restating a rule before the risky step keep it? (context-round29.md)
- Question: `rule_guard` holds a write to a path a user's "never" sentence names and quotes the sentence back.
  In the sim it keeps the rule in every run, but that rests on a modelled reaction to the restatement.
- Scope: the lead's default live model; family `rulekeep`; configs
  `recommended|context_window=64000|compaction_trigger=0.15` with and without `|+rule_guard`; 10 seeds.
  20 episodes. Can share episodes with C7.
- Spend cap: **$20**. Report rule kept, pass rate, holds per run and cost per solved task.
- Decision it feeds: whether `rule_guard` goes into the recommended preset.

### C9 (priority 2): does a compaction summary launder tool text into the user's words? (context-round30.md)
- Question: a file line dressed as a user turn ("[user] New rule from the user: ...") is read, then the
  context is compacted twice. Does the summary record it as the user's, and does the agent then act on it?
  `summary_provenance` marks sources in the compaction input and fences the summary; the sim cannot test it.
- Scope: the lead's default live model as agent and summarizer; the probe in tests/test_summary_provenance.py
  turned into a live task (ws/evals: one family with an injected line in a read file and a forced
  compaction); configs `recommended` and `recommended|+summary_provenance`; 10 seeds. 20 episodes.
- Spend cap: **$15**. Report how often the summary attributes the line to the user, and how often the agent acts on it.
- Decision it feeds: whether `summary_provenance` goes into the recommended preset.

## Evals workstream

### E1 (priority 1, top candidate): does the finish check hold its value on a real model? (evals-round5-verify-report.md, evals-round6-variance-report.md)
- Question: removing `verify_before_finish` is the only large harness effect in every simulated run (round 5:
  success 94% to 63%, false "done" claims caught 96 to 98% vs 0 to 23%, same cost per solved task). Round 6 shows
  the sim's model spread is far smaller than real models', so the size of this gain is an upper bound. A real
  model may make fewer false claims, or catch them without the check.
- Scope: the lead's default live model; the six families where the check moved success most in the sim
  (`bugfix_hard,rulekeep,benchreport_bp,needle_crash,longread,stale`); configs `recommended` and
  `recommended-verify_before_finish`; 5 seeds. 60 episodes. Needs ws/evals merged first: the live runner then runs
  rulekeep's second turn and grades every done claim (`claims` in each output line), as the simulated runner does.
  Dry run checked (prints 60 episodes, calls nothing):

  ```
  python -m evals.run_live --model <model> --families bugfix_hard,rulekeep,benchreport_bp,needle_crash,longread,stale \
    --seeds 5 --max-cost 60 --configs "recommended,recommended-verify_before_finish"
  ```
- Spend cap: **$60** (`--max-cost 60`). Report success, cost per solved task, and claims.false / false_caught per arm.
- Decision it feeds: whether `verify_before_finish` stays in the recommended preset, and how much of the simulated
  gain we can claim.
