# Tools round 21: mask MCP tools a server drops, to keep the prompt cache

Switch: `mcp_mask_removed_tools` (default on). Setting: `cfg.extra["mcp_mask.max_masked"]`
(default 16 per server). Source: Manus, "mask tools instead of
removing them; keep the prefix byte-stable" (research log, international labs watch).

## What it does
When a server sends `notifications/tools/list_changed` and a tool the model can see is gone,
the harness keeps that tool's schema in the tool block byte for byte and swaps its function for
one that fails with "X is no longer offered by MCP server S; it stays listed only so the prompt
cache is kept". The change note tells the model the tool is removed and that calls now fail. If
the server brings the tool back, the original function (ledger wrapper included) is restored and
announced as added. A deferred tool that was never loaded is not in the prompt, so it is simply
dropped. Past the cap, removed tools are deleted as before.

## Eval (`python -m harness.tools.bench.mcp_cache`)
4 turns reading 60-line outputs, one call that changes the tools, 4 more turns, finish; usage
from the harness prefix-cache simulator.

| change | re-billed tokens (delete / mask) | cache writes (delete / mask) | cost $ (delete / mask) |
|---|---|---|---|
| remove only | 2224 / 0 | 6121 / 3945 | 0.0327 / 0.0253 |
| add only | 1164 / 1164 | 5354 / 5354 | 0.0302 / 0.0302 |
| reword only | 2195 / 2195 | 6123 / 6123 | 0.0328 / 0.0328 |
| remove + add | 2236 / 1164 | 6169 / 5376 | 0.0329 / 0.0303 |
| remove + add + reword | 2238 / 1976 | 6176 / 6193 | 0.0330 / 0.0331 |

The saving grows with the conversation that sits after the tool block (remove only):

| turns before the change | re-billed tokens (delete / mask) | cost $ (delete / mask) |
|---|---|---|
| 2 | 1695 / 0 | 0.0260 / 0.0204 |
| 8 | 3223 / 0 | 0.0465 / 0.0356 |
| 16 | 5289 / 0 | 0.0782 / 0.0602 |

A removal mid-session costs about 23% more for the whole episode when the tool is deleted, and
nothing extra when it is masked. The masked schema itself costs a few tokens per request at the
cache-read price. When the server also rewords a tool, the break happens anyway, so masking
saves little there (the last row); it never costs more than a few tokens.

Calling a masked tool and calling a deleted one both waste one turn; the masked one says why.

## Findings for the lead
- Adding a tool is never free in this layout: tools render before the system prompt, so an
  appended tool shifts the system prompt and every message (1164 re-billed tokens above). New MCP
  tools already go behind tool search when a catalog is on, which delays that break until the
  model loads them. A possible later round: load searched tools as a message, not the tool block
  (the OpenAI tool-search approach in the research log), which needs a core change.
- Rewording a description always breaks the cache. Keeping the old wording and putting the new
  one in a note would save that, but the model would then read a stale description; I have not
  built it.

## Recommended list
The switch is on by default, so no change to `harness/recommended.py` is needed for it.

Tests: `tests/test_tools_mcp_mask.py` (6), plus `tests/test_tools_mcp_refresh.py` updated for
the masked tool and the fixture's new `relock` tool and `FAKE_CHANGE_MODE` setting.
