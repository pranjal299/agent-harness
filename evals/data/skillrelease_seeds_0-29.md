# Skills family (skillrelease), seeds 0-29

Sign-off right = the last line names the approver the skill gives (only the skill body has it). Success vs the preset is paired by seed and profile; 95% cluster-bootstrap CI. 90 runs a config, 3 profiles pooled.

| config | success | sign-off right | skill reloads a run | cost a run | success vs preset |
|---|---|---|---|---|---|
| recommended | 2% | 56% | 0.62 | $0.260 | +0.0 [+0.0, +0.0] |
| recommended|skills_mode=inline | 6% | 79% | 0.00 | $0.366 | +3.3 [+0.0, +8.9] |
| recommended|context.clear_skip_tools=load_skill | 2% | 91% | 0.07 | $0.254 | +0.0 [+0.0, +0.0] |
| recommended-episode_eviction | 2% | 56% | 0.62 | $0.260 | +0.0 [+0.0, +0.0] |
| recommended-clear_old_tool_results | 47% | 73% | 0.17 | $0.251 | +44.4 [+36.7, +52.2] |
| recommended|clear_keep_last=20 | 47% | 73% | 0.17 | $0.252 | +44.4 [+36.7, +52.2] |

By profile (sign-off right): rec: weak 33%, mid 57%, strong 77%; rec|skills_mode=inline: weak 50%, mid 87%, strong 100%; rec|context.clear_skip_tools=load_skill: weak 80%, mid 93%, strong 100%; rec-episode_eviction: weak 33%, mid 57%, strong 77%; rec-clear_old_tool_results: weak 40%, mid 83%, strong 97%; rec|clear_keep_last=20: weak 40%, mid 83%, strong 97%
