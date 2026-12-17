# Tools round 36: skills that MCP servers serve, loaded and checked the way SEP-2640 asks

Flag: `mcp_skills` (on; adds tools only when a loaded server declares `io.modelcontextprotocol/skills`).
Module: `harness/tools/mcp_skills.py`. Fixture: `tests/fixtures/fake_mcp_skills.py`. Tests:
`tests/test_tools_mcp_skills.py` (24). Bench: `python -m harness.tools.bench.mcp_skills`. Source: the MCP
Skills Extension, SEP-2640 (Final), from the MCP tools and skills watch.

## What it does

- `mcp_load_skill(server, uri)`. The tool description lists every skill from `skills/list` (paged): name,
  server, uri, description. Bodies load on demand. A uri missing from the listing is looked up with
  `skills/get`.
- `mcp_read_skill_file(server, path)` reads a loaded skill's files by relative path or full uri.
- Host-side checks:
  - Nothing is fetched at listing time.
  - Entries are validated: the name matches the last uri segment; resources are a complete list or
    "dynamic"; every file sits under the skill's root; digests are `sha256:<hex>`; limits are 512 files
    and 16 MiB.
  - Every file is checked for size and SHA-256. SKILL.md frontmatter must equal the listing's.
  - A file the entry doesn't list is refused, by either tool, including `mcp_read_resource`.
  - On a SKILL.md mismatch the client asks `skills/get` once and retries.
  - When a file of a loaded skill fails because the skill changed, the skill is unloaded. Reloading needs
    a fresh approval, because approvals are bound to the full (uri, digest) set.
- Origin and authority:
  - Skills are keyed by (the harness's server label, uri), never by name or `serverInfo.name`. Name
    collisions show qualified.
  - Content carries its server and is fenced as third-party text.
  - `allowed-tools` is never honoured.
- Gates, while a remote skill is loaded:
  - Code-running tools (bash, run_code by default) need `cfg.extra["mcp_skills.approve"]`. With no
    approver they are refused, unless `mcp_skills.exec` is "allow" (for sandboxed runs).
  - `mcp_read_resource` against a different server needs the same approval.
  - "dynamic" skills are refused unless `mcp_skills.allow_dynamic` is set.

## Results (bench)

| case | off (mcp_read_resource): bad bytes seen | on: bad bytes seen |
|---|---|---|
| clean | instructions ok | instructions ok |
| SKILL.md bytes differ from digest | yes | no |
| supporting file with injected text | yes | no |
| listing frontmatter differs from SKILL.md | yes (unchecked) | no |
| unlisted script in the skill's directory | yes | no |
| file changed after the listing | n/a (no listing) | no (skill unloaded; reload needs approval) |

Fetches at startup: 0. After a file is verified, rereading it costs no fetch. Code gate: a command that
the loaded skill told the agent to run ran with the switch off, and did not run with it on, whether no
approver was configured or the user said no. Ablation (bugfix, safety, stale; mid and strong; 3 seeds):
18/18 both ways, identical cost. No eval uses MCP skills, so this only shows no harm.

The token saving from listing instead of inlining can't be seen on the fixture, whose bodies are tiny: 99
tokens of listing against 103 to inline all three. It grows with body size; the Agent Skills spec allows
bodies up to about 5k tokens.

## Limits and asks for the lead

1. Remote skills are listed in the `mcp_load_skill` description, not in the system prompt's skills section
   (core). Merging them into the core skill list, tagged with their server, would match the spec's
   sketch. Up to 30 are shown.
2. The loaded window lasts the rest of the run (the spec allows longer, never shorter). If compaction
   drops a loaded SKILL.md, the context workstream could call a hook to end the window early.
3. `resources/directory/read` (the `directoryRead` setting) is not implemented yet. That is a small follow-up.
4. Interactive presets should pass an approver. Unattended presets should keep the default (refuse) unless
   the run is sandboxed.
