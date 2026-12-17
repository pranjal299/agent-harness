# Tool layer, round 4: loading MCP servers safely

`harness/tools/mcp_config.py`: `load(config)` reads the common `mcpServers` format (stdio
`command`/`args`/`env` or HTTP `url`/`headers`), fills `${VAR}` from the environment so tokens
stay out of the file, starts each server, and returns `LoadedServers(tools, clients, errors,
warnings)`. Pass `tools` as `Agent(catalog=...)`. A server that fails to start lands in
`errors`; the rest still load.

Switch `mcp_sanitize` (default on):
- rewrites tool names to `^[a-zA-Z0-9_-]{1,64}$` (model APIs refuse dots, slashes and names over
  64 characters, which MCP allows) and resolves collisions with a numeric suffix
- removes invisible and control characters from descriptions and caps them at 1024 characters
  (`mcp_sanitize.max_description`)
- reports descriptions with instruction-like text (`<IMPORTANT>`, "ignore previous
  instructions", references to ~/.ssh or .env) in `warnings`; `mcp_sanitize.drop_suspicious`
  leaves such tools out

No eval: these are correctness and safety mechanics, covered by tests (a stdio server with a
poisoned, over-long, dotted tool name; an HTTP server with a bearer token from the environment;
a server that exits at start; a disabled server). The suspicious-text check is a heuristic and
will miss rewordings; it is a tripwire for the user, not a defence.

Also: the stdio client now closes all pipes of a server that already exited (no ResourceWarning).
