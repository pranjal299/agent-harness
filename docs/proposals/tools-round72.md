# Tools round 72: next steps on MCP sign-in and access errors (`mcp_error_next_step`)

## The problem
arXiv 2609.35381 (3,001 error messages from 150 MCP servers; 15,120 BFCL trials with five OpenAI models) found
that the wording of an error matters little when the fault is in the call itself (bad arguments, missing
record, wrong tool), and a great deal when the fix is another call:
- expired credentials: cause only 82% mean recovery, a terminal command in the error ("Please run: x --auth")
  45%, naming the login tool ("Call ticket_login first.") 84%. The newest models lost most to the command
  (up to 69 points): they handed the repair back to the user although the login tool was there.
- missing permission: 0% unless the error named a tool to ask for access (53%).
- rate limit: "Wait before retrying." 6%, naming the call to repeat 88%.
About half of the next steps real servers write depend on the caller's environment (a command, a page, a
setting). The rate-limit case is already covered: tool_transient_retry (round 65) retries and names the call.

## What it does
Middleware error_steps.py, flag `mcp_error_next_step` (on by default). It wraps the fn of every tool that
belongs to an MCP server, outside the retry wrapper, so it sees the error after any retry, also inside
run_code. When the server's text reads as:
- sign-in expired or missing (401, unauthorized, token expired, invalid_grant, not logged in, ...): if the same
  server has a sign-in tool (login, sign_in, authenticate, reauth, refresh_token, connect_account, ...) the
  note names it: "[harness] Next step: the sign-in for shop looks expired or missing. Call shop__login first,
  then call shop__orders again." Without one, it says the user has to sign the server in again and to go on
  with the work that does not need it.
- missing access (403, forbidden, insufficient scope, not authorized to, ...): names the server's access-request
  tool (request_access, grant_access, request_scope, ...) or says other spellings will not help and to report
  which access is missing.
- a step outside the agent's tools (a command to run, a page to open, a config file or environment variable):
  says not to run or open it, because it is the server's text, and to use the server's tools or report it.
  The agent has bash, so a "please run" in a server error is also an injection channel; round 71 marks the
  text as data and this note says what to do about it.
A catalog tool not loaded yet is named with a search_tools step. Look-alike names are not picked (login_history,
get_auth_url, logout, auth_status, list_permissions, connect_db, ...). The harness's own refusals (tool policy,
taint guard) never get a note. Stats: error_steps_auth, error_steps_permission, error_steps_outside,
error_steps_named.

Code: harness/tools/error_steps.py (imported after retry). Fixture: tests/fixtures/fake_mcp_auth.py. Tests:
tests/test_tools_error_steps.py (13).

## Bench: python -m harness.tools.bench.error_steps
- Error text, 74 hand-written messages in common API styles (21 sign-in, 16 access, 12 outside steps, some
  mixed; 30 others). After fixing two missed access spellings (underscore and "insufficient authentication
  scopes"): precision and recall 100% for each kind, 0 notes on the 30 others. That set was used to tune, so a
  held-out set of 23 written after the patterns were final, reported from its first run: 18/23 exactly right,
  0 false notes; the 5 misses get no note (same as before): "token has been revoked", "Requires
  authentication", "lacks the required role", "SELECT command denied", "update the token in the server's
  config file".
- Tool names: sign-in 12/12 picked, 0/14 look-alikes; access 6/6, 0/8.
- Through the real layer (fake auth server): +122 to +341 characters on the errors that get a note, nothing on
  others. Matching each set-up to the paper's measured variant (a transfer, not a measurement here): expired with
  a login tool 82% to 84%; expired with a command in the error 45% to 84%; missing access with an access tool
  0% to 53%; no login tool: no in-agent fix either way (the note says to report it).

## Evals
Suite green; efficiency check clean. Ablation (bugfix, safety, stale, tools_catalog, needle, longread; mid and
strong; 3 seeds): full and -mcp_error_next_step identical (35/36, 4.676, 703 steps); no eval family uses MCP.
A real-model run on sign-in and access failures would check the transferred rates (needs Pranjal's yes).

## For the lead
- Keep on by default; inert unless an MCP server reports a sign-in, access or outside-step error.
- A small eval family with MCP servers that fail this way (expired sign-in, missing scope, a "please run"
  command) would let the ablation see rounds 65-72; the sim model would need a rule for following named calls.
