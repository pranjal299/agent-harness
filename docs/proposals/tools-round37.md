# Tools round 37: listing a remote skill's folders without trusting what the server adds later

Same flag as round 36 (`mcp_skills`). `mcp_read_skill_file` on a folder (`templates/`, `references`, or `.`
for the skill's root) now lists the folder's direct children.

- For a skill with a file list, the answer comes from the held entry, with no fetch. SEP-2640 says a
  directory read must not extend the manifest: a file the server added after the listing is not part of
  the skill until the entry is refreshed and approved again. Listing from the entry means the model never
  sees such a file offered as part of the skill.
- For a "dynamic" skill (allowed only with `mcp_skills.allow_dynamic`) there is no file list. The tool
  then calls `resources/directory/read`, but only on servers that declare `directoryRead: true`, follows
  `nextCursor`, and labels the listing as live and unverified.

Bench (`python -m harness.tools.bench.mcp_skills`, last part). After the listing, the server adds
`scripts/run.sh` to the git-workflow skill. A live directory read shows `SKILL.md, references, scripts`.
The skill's folder listing doesn't show `scripts/`, and 0 resources were fetched to produce it.

Tests: 3 new (27 in tests/test_tools_mcp_skills.py); 384 in the suite, all pass; efficiency check clean.
