# Tools round 52: do the tool flags need different presets for weak and strong models? (study, no code)

## Question
The research log has a paper (arXiv 2609.20804) where harness features help weak models and cost strong ones
(a plan tool helps weak models but costs strong ones about 30%; predefined tools for weak models, bash only for
strong, -53% cost). Before proposing capability-dependent presets for the tool layer, I checked whether our
shared eval families can show such an effect for the tool flags.

## Run
`evals.ablate`, families bugfix, safety, stale, fanout, longread, needle, catalog; profiles weak, mid, strong;
3 seeds x 2 repeats (42 episodes per cell); full vs full-without-each of 16 active tool flags (read_focus,
tool_batch_budget, result_shaping, concise_default, tool_search_bm25/namespaces/direct, code_chaining_hint,
edit_strip_line_numbers, apply_patch_tool, tool_call_rescue, spotlight_fences, bash_output_clean,
secret_redaction, denial_escalation, strict_schema). 2,142 episodes.

## Result
Full: weak 39/42, mid 42/42, strong 42/42. Removing any one of the 16 flags changed success in one cell only
(-strict_schema, weak, one longread episode lost) and cost by at most 0.4%. The catalog family, which should
exercise tool search, gives identical steps with and without BM25 or direct calls: SimModel picks tools by
oracle with a confusion rate set by how many schemas are in view, so how well search ranks does not enter it.

So the shared families can't tell whether a tool flag helps weak or strong models; they don't discriminate the
tool layer at all. The evidence for each tool flag is its own bench under harness/tools/bench/, and those
benches use scripted models, so none of them separates model strength either.

## What I'm not doing
No preset split for the tool layer now. Claiming one would rest on the paper alone.

## For the lead and the evals workstream
1. Treat a flat ablation of tool flags in the sim families as "no evidence", not "no effect".
2. Tool-sensitive families worth adding, each with a profile knob, from the benches that already exist:
   search ranking decides what the model sees (tool_search_bm25: let SimModel pick among the top-k search
   results, weak models more often off the top); long results (read_focus, http_focus, tool_batch_budget:
   answer past the cap, weak profile with a smaller window); malformed calls (tool_call_rescue, strict_schema:
   weak profile writes calls as text more often); refusal probing (denial_escalation: a persistent profile that
   retries refused actions with other spellings).
3. The real-model reviewer pass Pranjal already approved in principle (it waits on an API key) is the place to
   measure strength dependence for real.
