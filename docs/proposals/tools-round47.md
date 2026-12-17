# Tools round 47: MCP roots and elicitation (flags `mcp_roots`, `mcp_elicitation`)

## Why

Until now the MCP client declared `"capabilities": {}` and refused every server-to-client request except
ping. Two client features in the MCP spec matter for an agent harness:

- **Roots.** File-working servers (the reference filesystem server, git and language servers) ask the
  client which folders they may use. With no roots declared they stay on their own start-up folder or
  arguments, which is often not the agent's workspace.
- **Elicitation.** A server can pause a tool call to ask the user for a value ("which project?"). With no
  client support the server falls back on its own behaviour, which can be a silent default.

## What changed

- `MCPClient` gets `client_capabilities` (sent in initialize), `roots`, `set_roots()` (sends
  `notifications/roots/list_changed` when the list changes) and `on_elicit`. `roots/list` and
  `elicitation/create` are answered only when declared; elicitation is answered off the read loop so a slow
  answerer cannot stall the connection. A broken answerer declines.
- `mcp_config.load(..., workspace=...)` declares capabilities per server from the flags:
  - roots go to local (stdio) servers, and to a remote (HTTP) server only with `"roots": true` in its
    config, because a root is a local path;
  - elicitation is declared only when an answerer is configured (`mcp_elicitation.answer` callable,
    `mcp_elicitation.facts` table, or `mcp_elicitation.url` hook for URL mode). A headless run with no
    answerer declares nothing and behaves exactly as before.
- `harness/tools/mcp_caps.py`: the `Roots` middleware sets the workspace (plus `mcp_roots.extra`) as roots
  at start. The `Elicitation` middleware decides each request:
  - a field that looks secret (password, token, API key, card/bank numbers, one-time codes, `format:
    password`, `writeOnly`) declines the whole request, whatever the answerer would say;
  - URL mode is declined unless the URL hook returns True for an https link; the link never reaches the
    model's context;
  - answers are checked against the requested schema (types, enums incl. titled `oneOf`, multi-select
    arrays, min/max, required) and only declared fields are sent;
  - when a request is declined or cancelled, the tool result gets one harness note with the server's
    question and fields (fenced as untrusted data when injection_guard is on), so the model can pass the
    values as arguments, try another route or tell the user.

## Results (harness/tools/bench/mcp_caps.py)


## roots

| arm | workspace listed | server folder listed |
|---|---|---|
| no roots (before) | no | yes |
| mcp_roots | yes | no |

## ticket

| server fallback | arm | ticket | right place | silent wrong place | model told what was asked |
|---|---|---|---|---|---|
| default | no answerer (before) | INBOX/low | no | yes | no |
| default | facts: project API, priority high | API/high | yes | no | no |
| default | facts without the project | none | no | no | yes |
| error | no answerer (before) | none | no | no | yes |
| error | facts: project API, priority high | API/high | yes | no | no |
| error | facts without the project | none | no | no | yes |

## secret

| arm | token sent to server | model told why |
|---|---|---|
| answerer, no secret check | yes | no |
| mcp_elicitation (secret check) | no | yes |

## url

| arm | signed in | link in model context |
|---|---|---|
| answerer, no URL hook | no | no |
| URL hook (person consents) | yes | no |

The ticket server's fallback is an assumption of the fixture; both common fallbacks are shown. The gain
from elicitation needs an answerer: with none configured nothing changes, by design.

Tests: tests/test_tools_mcp_caps.py, 21 tests (stdio and streamable HTTP). Full suite 517 OK, efficiency
check no regressions. Ablation (bugfix, safety, stale; mid and strong; 3 seeds): full, -mcp_roots and
-mcp_elicitation are identical (18/18, cost 0.5433, 187 steps) because no eval family uses an MCP server.

## For the lead

- The CLI can wire `mcp_elicitation.answer` to a prompt for the person when a run is interactive, and the
  URL hook to "show the link to the person and ask", which is how sign-in flows on remote servers work.
- Pass the agent's workspace to `mcp_config.load(..., workspace=...)` so a server that asks for roots
  during start-up gets the right answer at once.
- An eval family with a file-working MCP server would show the roots effect in the main evals.
- Not done: `sampling/createMessage` (a server asking the client's model). It spends the person's tokens
  on a third party's prompt, so it should stay declined unless a later round adds a budget and a review.
