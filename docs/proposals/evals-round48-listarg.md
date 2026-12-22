# Evals round 48: listarg, a family for list_shape_repair; families that name their target flag

Lead round 52 merged list_shape_repair (tools round 124) with every gate family identical. listarg
(evals/tasks/listarg.py, an extra family) is a task whose simulated model sometimes sends a list as one comma
string: record_update(record_id, values) with four item schemas (free tags, enum states, email format, free labels
described as comma-separated). Assumption: the string is sent with prob. 0.3; after a refusal the array is sent.
Success: one update, to the named record, with the meant values (the grader audit's duplicate and wrong-target
probes fail; the first version passed both, fixed before any result was kept).

Results (simulated, 360 runs a config; evals/data/listarg_seeds_*.md):

| config | seeds 0-119 | seeds 1000-1119 |
|---|---|---|
| recommended | 99%, 0 silent wrong | 99%, 0 |
| -list_shape_repair | 79%, 74 silent wrong (-20 pts) | 74%, 91 (-25 pts) |
| -strict_schema | 99% | 99% |
| minimal | 96% | 96% |

Read: the failure the repair removes is one that strict_schema's own coercion creates (a comma string wrapped as one
item, no error). Without strict_schema the plain check refuses the string and the model resends, so -strict_schema
also scores 99% here. By schema the loss is in free tags (-35), labels (-26) and emails (-20); enum states are caught
by the enum check either way. The size scales with the assumed string rate: -2 at 0.1, -17 at 0.3, -37 at 0.6
(evals/data/listarg_string_rate_sensitivity.txt).

Gate: the 2-seed map row for list_shape_repair stays blind (neither seed draws a string), so a family can now name
the flag it was built for (`targets`). gate.families_for always adds such a family when its flag changes, with a note
that the map saw nothing on its seeds. Set on listarg, jobwait, shapedrift, emptyfilter and overcap.
