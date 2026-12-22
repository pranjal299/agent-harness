# Skills family (skillrelease), seeds 100-129

Sign-off right = the last line names the approver the skill gives (only the skill body has it). Success vs the preset is paired by seed and profile; 95% cluster-bootstrap CI. 90 runs a config, 3 profiles pooled.

| config | success | sign-off right | skill reloads a run | cost a run | success vs preset |
|---|---|---|---|---|---|
| recommended | 2% | 54% | 0.54 | $0.261 | +0.0 [+0.0, +0.0] |
| recommended|skills_mode=inline | 4% | 76% | 0.00 | $0.367 | +2.2 [+0.0, +5.6] |
| recommended|context.clear_skip_tools=load_skill | 3% | 92% | 0.08 | $0.256 | +1.1 [+0.0, +3.3] |
| recommended-episode_eviction | 2% | 54% | 0.54 | $0.261 | +0.0 [+0.0, +0.0] |
| recommended-clear_old_tool_results | 43% | 76% | 0.20 | $0.252 | +41.1 [+34.4, +47.8] |
| recommended|clear_keep_last=20 | 43% | 76% | 0.21 | $0.256 | +41.1 [+34.4, +47.8] |

By profile (sign-off right): rec: weak 43%, mid 57%, strong 63%; rec|skills_mode=inline: weak 53%, mid 80%, strong 93%; rec|context.clear_skip_tools=load_skill: weak 80%, mid 97%, strong 100%; rec-episode_eviction: weak 43%, mid 57%, strong 63%; rec-clear_old_tool_results: weak 40%, mid 90%, strong 97%; rec|clear_keep_last=20: weak 40%, mid 90%, strong 97%
