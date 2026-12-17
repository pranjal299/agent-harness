"""Next steps on MCP sign-in and access errors (tools round 72): does the harness spot them and name the right tool?

Part 1, error text. 74 hand-written error messages in the styles common API and MCP servers use (HTTP status
lines, OAuth error codes, SDK exceptions, plain sentences), labeled by hand: sign-in expired or missing (21, 3 of
them with a command or page too), missing access (16, 2 with a command or page too), a step outside the agent's
tools such as a command, page or setting (12 in all), and 30 other errors that must get no note (bad arguments, not found, rate limits, 5xx, conflicts,
validation). Counted: precision and recall per kind, and notes on the 30 others (false alarms).

Part 2, tool names. 40 hand-written tool names from the kinds of servers that have them (sign-in, access
requests) and look-alikes that must not be picked (login_history, get_auth_url, logout, list_permissions,
connect_db, ...). Counted: sign-in and access picks right and wrong.

Part 3, through the real layer. The fake auth server (tests/fixtures/fake_mcp_auth.py) with four set-ups:
expired sign-in with a login tool, the same with a terminal command in the error, no login tool, and missing
access with an access tool. For each, the text the model gets with the switch off and on, and the
characters added. Then what the measured rates in arXiv 2609.35381 (mean recovery over five OpenAI models on
BFCL tasks, Table 6) would predict for each set-up, by matching the text the model gets to the paper's
variant. That is a transfer of someone else's numbers, not a measurement here; checking it needs a real model.

    python -m harness.tools.bench.error_steps
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools import mcp_config
from harness.tools.error_steps import is_access, is_signin, kinds
from harness.types import ToolCall

FIX = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fake_mcp_auth.py"

# (text, expected kinds)
A, P, O = "auth", "permission", "outside"
CORPUS: list[tuple[str, set]] = [
    ("401 Unauthorized", {A}), ("HTTP 401: Bad credentials", {A}), ("Error: access token expired", {A}),
    ("invalid_grant: The refresh token has been revoked", {A}), ("invalid_token: token is expired", {A}),
    ("Session expired. Please log in again.", {A}), ("You are not logged in.", {A}),
    ("Authentication required", {A}), ("Unauthenticated: request lacks valid credentials", {A}),
    ("Your credentials are no longer valid", {A}), ("API key is invalid or has been revoked", {A}),
    ("Login required to view this resource", {A}), ("OAuth token has expired; re-authorize the app", {A}),
    ("AuthenticationError: authentication failed for user", {A}), ("Please sign in again to continue", {A}),
    ("Request failed with status code 401", {A}), ("The session has ended. Please reconnect.", {A}),
    ("Expired credentials for the workspace", {A}),
    ("403 Forbidden", {P}), ("HTTP 403: Resource not accessible by integration", {P}),
    ("insufficient_scope: token requires the repo scope", {P}), ("Missing permission: calendar.write", {P}),
    ("You are not authorized to delete this project", {P}), ("Access denied for user bot@example", {P}),
    ("Permission denied: cannot write to shared drive", {P}), ("The app does not have access to this channel", {P}),
    ("This action requires the admin:org permission", {P}), ("missing_scope: chat:write", {P}),
    ("Not allowed to modify archived records", {P}), ("Insufficient permissions to view billing", {P}),
    ("Error 403: the caller lacks permission", {P}), ("Request had insufficient authentication scopes", {P}),
    ("Token expired. Please run: npx shop-mcp --auth", {A, O}), ("Not logged in. Run `gh auth login` first.", {A, O}),
    ("Unauthorized. Visit https://app.example/settings/tokens to make a new token", {A, O}),
    ("API key missing: set the SHOP_API_KEY environment variable", {O}),
    ("Configure the server in claude_desktop_config.json", {O}),
    ("Open https://console.example/iam to grant access", {O}),
    ("403 Forbidden. Ask an admin to enable it in the admin console", {P, O}),
    ("Missing scope. Run `mcp-shop login --scopes reports` to add it", {P, O}),
    ("Rate limited. Enable higher limits in your dashboard settings", {O}),
    ("Connection refused. Please run: docker start shop-db", {O}),
    ("Export SHOP_TOKEN=... before starting the server", {O}),
    ("Server misconfigured; edit your .env and restart", {O}),
    ("Invalid argument 'sku': expected 8 characters", set()), ("Order 1234 not found", set()),
    ("429 Too Many Requests. Retry after 30 s.", set()), ("HTTP 503 Service Unavailable", set()),
    ("Validation failed: email must be a valid address", set()), ("Conflict: branch already exists", set()),
    ("Internal server error", set()), ("Query timed out after 30s", set()), ("Unknown field 'colour'", set()),
    ("File is too large (max 10 MB)", set()), ("No results for 'q3 revenue'", set()),
    ("Cannot parse date '31/02/2026'", set()), ("Duplicate key: id 42", set()), ("Payment declined", set()),
    ("The calendar is read-only", set()), ("Message too long (max 4000 characters)", set()),
    ("Invalid cursor; start the listing again", set()), ("Repository is archived", set()),
    ("Quota exceeded for today", set()), ("Unsupported file type .heic", set()),
    ("Merge blocked: 2 checks failing", set()), ("Invalid JSON in body", set()),
    ("The author field is required", set()), ("Search authors failed: index rebuilding", set()),
    ("Token count exceeds the model limit", set()), ("Too many authors listed (max 10)", set()),
    ("Login page layout changed; selector not found", set()), ("Sign-in events export is empty", set()),
    ("Access log rotated; no entries before Dec 1", set()), ("Permissions list is empty for this role", set()),
]
# Written after the patterns were final and reported from their first run, unchanged (Part 1 was used to tune).
HELD_OUT: list[tuple[str, set]] = [
    ("HTTP/1.1 401 Unauthorized: jwt expired", {A}), ("Your Slack token has been revoked", {A}),
    ("Credentials expired for account ops@example", {A}), ("Error: not authenticated. Call login.", {A}),
    ("AADSTS700082: The refresh token has expired due to inactivity", {A}),
    ("GitHub API: Requires authentication", {A}), ("Session token invalid; sign in again", {A}),
    ("Access to this repository is forbidden", {P}), ("The caller does not have permission", {P}),
    ("User lacks the required role to approve", {P}), ("ERROR 1142: SELECT command denied to user", {P}),
    ("insufficient_permissions: files.write required", {P}),
    ("Install the CLI and run `shop auth` to continue", {O}), ("Go to https://example.app/connect to link Drive", {O}),
    ("Please update the token in the server's config file", {O}),
    ("Record not found: invoice 77", set()), ("Field 'amount' must be positive", set()),
    ("503: upstream connect error", set()), ("Rate limit exceeded, retry in 10s", set()),
    ("The file is locked by another user", set()), ("Daily export limit reached", set()),
    ("Calendar event overlaps an existing event", set()), ("Workspace is over its storage quota", set()),
]
SIGNIN_YES = ["login", "log_in", "signIn", "sign_in", "authenticate", "authorize", "reauth", "re_authenticate",
              "refresh_token", "refreshAuth", "connect_account", "relogin"]
SIGNIN_NO = ["login_history", "get_auth_url", "list_logins", "auth_status", "logout", "sign_out", "refresh_cache",
             "refresh_index", "connect_db", "authors", "audit_logins", "get_login_link", "check_auth", "auth_events"]
ACCESS_YES = ["request_access", "requestAccess", "grant_access", "request_scope", "ask_permission", "request_permissions"]
ACCESS_NO = ["access_log", "list_permissions", "get_access", "request_refund", "grant_list", "permissions_status",
             "revoke_access", "ask_question"]


def part1() -> None:
    print(f"Part 1: kinds read from {len(CORPUS)} error messages")
    for k in (A, P, O):
        tp = sum(1 for t, e in CORPUS if k in e and k in kinds(t))
        fp = sum(1 for t, e in CORPUS if k not in e and k in kinds(t))
        fn = sum(1 for t, e in CORPUS if k in e and k not in kinds(t))
        print(f"  {k:11} precision {tp}/{tp + fp}  recall {tp}/{tp + fn}")
        for t, e in CORPUS:
            if (k in e) != (k in kinds(t)):
                print(f"      {'missed' if k in e else 'false'}: {t}")
    others = [t for t, e in CORPUS if not e]
    alarms = [t for t in others if kinds(t)]
    print(f"  notes on the {len(others)} other errors: {len(alarms)}")
    right = sum(1 for t, e in HELD_OUT if set(kinds(t)) == e)
    print(f"Part 1b: {len(HELD_OUT)} held-out messages, kinds exactly right: {right}/{len(HELD_OUT)}")
    for t, e in HELD_OUT:
        if set(kinds(t)) != e:
            print(f"      expected {sorted(e) or 'none'}, got {kinds(t) or 'none'}: {t}")


def part2() -> None:
    print("\nPart 2: picking the sign-in and access tool by name")
    for label, fn, yes, no in (("sign-in", is_signin, SIGNIN_YES, SIGNIN_NO), ("access", is_access, ACCESS_YES, ACCESS_NO)):
        hit = sum(fn(n) for n in yes)
        wrong = [n for n in no if fn(n)]
        print(f"  {label:8} picked {hit}/{len(yes)}; look-alikes picked {len(wrong)}/{len(no)} {wrong or ''}")


SETUPS = [  # name, env, tool, paper variant off, paper variant on (mean recovery %, arXiv 2609.35381 Table 6)
    ("expired, login tool", {}, "shop__orders", ("cause only", 82), ("names the login call", 84)),
    ("expired + command in error", {"AUTH_MESSAGE": "Token expired. Please run: npx shop-mcp --auth"},
     "shop__orders", ("unavailable step", 45), ("names the login call", 84)),
    ("expired, no login tool", {"AUTH_TOOLS": "orders,report"}, "shop__orders", ("cause only", None),
     ("cause only", None)),
    ("missing access, access tool", {}, "shop__report", ("cause only", 0), ("names the access call", 53)),
]


def part3() -> None:
    print("\nPart 3: through the real layer (fake auth server)")
    ws = Path(tempfile.mkdtemp())
    try:
        full = HarnessConfig.full()
        arms = {"off": full.without("mcp_error_next_step"), "on": full}
        for name, env, tool, voff, von in SETUPS:
            outs = {}
            for arm, cfg in arms.items():
                conf = {"mcpServers": {"shop": {"command": sys.executable, "args": [str(FIX)], "trusted": True,
                                                "env": env}}}
                with mcp_config.load(conf, cfg, request_timeout_s=5) as loaded:
                    a = Agent(ScriptedModel([]), ws, cfg, catalog=loaded.tools)
                    outs[arm] = str(a._execute_call(ToolCall("c", tool, {}))[1])
            note = outs["on"].split("[harness] Next step:", 1)[-1].strip() if "Next step" in outs["on"] else "(none)"
            pred = (f"paper rate {voff[1]}% -> {von[1]}%" if voff[1] is not None
                    else "no in-agent fix (paper tasks always had a login tool)")
            print(f"  {name}: +{len(outs['on']) - len(outs['off'])} chars; {pred}")
            print(f"      note: {note[:150]}{'...' if len(note) > 150 else ''}")
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> None:
    part1()
    part2()
    part3()


if __name__ == "__main__":
    main()
