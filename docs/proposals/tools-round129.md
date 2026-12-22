# Tools round 129: private data stays out of tool fields the task didn't need (`sensitive_arg_check`)

**Idea.** "Required vs optional schema field" (2612.25781, ideas log): one extra field on a submission tool, same
name, type and description, moved an unrelated sensitive value from earlier tool results into the call in 1.3% of
runs when the field was absent, 15.3% when optional and 71.8% when required (5 models, 90 tasks). A prompt warning
helped only some models; the authors suggest the harness treat such fields as optional.

**Built.** `harness/tools/sensitive.py`, flag `sensitive_arg_check` (default on). For calls to outside tools that are
not read-only, an argument whose name marks private data (government ids, date of birth, pay and account numbers,
health, credentials, protected traits) passes only when the user's task contains the value or names that kind of
data. Otherwise an optional field is dropped (one line on the result names the field, never the value) and a
required one stops the call with a tool error asking to check with the user. Options: `sensitive_arg_check.allow`
(field or tool:field), `sensitive_arg_check.mode = "refuse"`.

**Evidence.** `harness/tools/bench/sensitive_args.py` (simulated agent fills every field it can, as in the paper).
- Dev: transfers 3 to 0; both legitimate cases still sent.
- Held-out (written before the first run, run once): transfers 4 to 1; both legitimate cases still sent. The one left
  is an SSN written into a free-text notes field: this checks field names, not content. Not fixed this round; a
  content check would need a fresh held-out set.
- Suite 1,151 OK; efficiency clean; 18-family ablation 138/162, cost 25.273, 3613 steps with and without;
  tools_catalog paired wins 0, losses 0.

**Limits.** Names only (free text not seen); a task that names the data kind ("her date of birth") lets any value
of that kind through; local tools are not checked.
