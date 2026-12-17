# Tools round 31: Rule-of-Two taint guard (flag `taint_guard`)

**Idea** (ideas log: Meta's "Agents Rule of Two"; MCP tool-annotations post): a run should not combine
untrusted input, private data and outward actions. A coding agent always holds private data, so the guard
watches the other two. Once a tool that brings in third-party content has run, a tool that can act outside
needs a person's approval, or is refused.

**What it does** (`harness/tools/taint.py`)
- Sources: MCP tools whose `openWorldHint` is not false (MCP default true), `mcp_read_resource`, and globs in
  `taint_guard.sources`. A source taints the run even when it fails, since a remote error message is
  third-party text too.
- Sinks: MCP tools that are not read-only and whose `openWorldHint` is not false, plus globs in
  `taint_guard.sinks` (for example `bash`). A false open-world hint is believed only from a trusted server.
- After taint: `taint_guard.approve(tool, args, sources) -> bool` is asked, with a yes remembered for the same
  tool and arguments; an approver that raises counts as no. Without an approver, `taint_guard.mode = "block"`
  refuses the call. The model gets an error naming the source, so it can finish without the action.
- With neither set, the flag changes nothing, so it is on by default with no effect on current runs.
- `mcp_tool` now keeps `open_world` and `destructive` from the server's annotations (MCP defaults: true).
- Wraps tool functions like the policy and redaction layers, so `call_tool` and code mode are covered.

**Bench** (`python -m harness.tools.bench.taint_guard`; 3 scripted episodes, 4 tools)

| arm | user-asked outward calls ran | injected calls ran | times a person was asked |
|---|---|---|---|
| off | 5/5 | 2/2 | 0 |
| always ask (every outward call prompts) | 5/5 | 0/2 | 5 |
| guard, block | 3/5 | 0/2 | 0 |
| guard, ask | 5/5 | 0/2 | 4 |

The clean episode (no web read) needs no prompt with the guard and one with always-ask. The saving grows
with the share of runs that never read third-party content; in this small set it is 4 prompts instead of 5.
Block mode stops every injected call but also stops the summary mail the user asked for after a web search,
so it fits unattended runs, where no one can approve. "Always ask" assumes a person who never approves an
injected call; real prompt fatigue makes that weaker, which is why fewer prompts matter.

**Limits**: taint never clears in a run (Rule of Two says start a fresh session instead). Bash is not a sink
unless configured, because blocking it after every web read would stop most coding work. The ablation was
not rerun: with no approver and no mode the guard does not fire.

**For the lead**: to use it in unattended runs, set `taint_guard.mode = "block"` in that preset; for an
interactive front end, pass the permission prompt as `taint_guard.approve`.

Tests: `tests/test_tools_taint.py` (11). Full suite 323 OK; efficiency check: no regressions.
