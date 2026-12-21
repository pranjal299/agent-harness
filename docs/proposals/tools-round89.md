# Tools round 89: the last per-call registry scans

**No flag** (same behavior). **Files:** harness/tools/mcp_lint.py (`_scan`), harness/tools/mcp_config.py
(`McpToolRefresh` collects MCP clients only when the registry changed; it still checks every client's
change notice and TTL on each call).

Round 88 left per-call time growing with the catalog (0.31 ms at 2,000 tools). A profile showed the rest
was two more walks: the description linter looking for new MCP tools before every call, and the refresh
check collecting MCP clients from every tool after every call. Both now use the registry version.

Per-call time, same bench as round 88 ("before" disables the version guard everywhere):

| catalog size | before | after round 89 |
|---|---|---|
| 5 | 0.195 ms | 0.151 ms |
| 150 | 0.313 ms | 0.140 ms |
| 500 | 0.682 ms | 0.152 ms |
| 2,000 | 2.192 ms | 0.142 ms |

Per-call harness time no longer depends on catalog size. Suite 955 OK; efficiency check clean;
18 families with the full config 138/162, cost 25.273, 3613 steps (unchanged).
