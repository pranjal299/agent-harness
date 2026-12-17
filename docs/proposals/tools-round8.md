# Tools round 8: is the tool list cache-stable, and what do offered tools cost?

**Status:** measured, nothing built. New bench `harness/tools/bench/tool_usage.py`. Two notes for the lead.

## Question
Manus (ideas log) keeps the tool list byte-stable and masks tools instead of removing them, because any change to the tool list breaks the prompt cache. Vercel and Glean (ideas log) report gains from a small core toolset. Does either apply to this harness?

## Tool list stability (full config, 5 seeds x 3 profiles, all 13 families)
Across 3,871 consecutive request pairs, the tool list never changed within a conversation. The 46 differences were all sub-agent requests (a different system prompt, so a separate cache prefix anyway). The system prompt was also byte-stable. Deferred catalog tools are reached through `call_tool`, which keeps the list fixed; `tool_search_direct` (appends, off by default) is the only mode that grows it, and it appends, which keeps the prefix.

**Conclusion:** tool masking would add nothing measurable here. Not built.

## What each offered tool costs
| tool | schema tokens | turns offered | calls | families calling it | share of schema tokens |
|---|---|---|---|---|---|
| todo_write | 147 | 4066 | 169 | 1 | 11.7% |
| edit_file | 138 | 4066 | 237 | 4 | 10.9% |
| spawn_subagents | 138 | 3759 | 15 | 1 | 10.1% |
| run_code | 110 | 4066 | 0 | 0 | 8.7% |
| spawn_subagent | 110 | 3759 | 8 | 1 | 8.1% |
| read_file | 100 | 4066 | 1517 | 9 | 7.9% |
| grep | 96 | 4066 | 387 | 4 | 7.6% |
| bash | 91 | 4066 | 183 | 4 | 7.2% |
| finish | 84 | 4066 | 489 | 13 | 6.7% |
| write_file | 82 | 4066 | 232 | 5 | 6.5% |
| note | 79 | 4066 | 788 | 3 | 6.3% |
| list_dir | 61 | 4066 | 191 | 12 | 4.8% |
| read_notes | 30 | 4066 | 28 | 3 | 2.4% |
| call_tool | 90 | 197 | 91 | 2 | 0.3% |
| search_tools | 78 | 197 | 52 | 2 | 0.3% |
| start_service | 59 | 171 | 125 | 1 | 0.2% |
| crm_search_customers | 102 | 56 | 15 | 1 | 0.1% |
| orders_list | 91 | 56 | 14 | 1 | 0.1% |
| orders_refund | 45 | 56 | 12 | 1 | 0.0% |

## Notes for the lead
1. **run_code is offered on every turn and never called by the sim** (8.7% of schema tokens). A suite-wide paired ablation (8 families, 10 seeds x 3 profiles) of `full-code_mode` gives identical outcomes (0 wins, 0 losses) and about 1% lower cost. That doesn't mean code mode is worthless: the sim's oracle only writes code when round 5's chaining hint is on, where it helped mid and strong profiles. It means the suite can't currently value code mode, so its default-on rests on outside evidence (Glean, Anthropic), not on these evals. A family where code mode should win (bulk work over many records) would settle it; that is for ws/evals.
2. **spawn_subagent and spawn_subagents are offered everywhere and called only in planfan** (18% of schema tokens together). Same situation, owned by ws/planning.

Both costs are small because the tool list is cached (cache reads cost a tenth of fresh input), so neither is urgent.
