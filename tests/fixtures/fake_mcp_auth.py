"""A stdio MCP server whose calls need a sign-in or extra access (tools round 72). Stdlib only.

Tools: orders (fails with AUTH_MESSAGE until login is called), report (fails with PERM_MESSAGE until
request_access is called), login, request_access, login_history (a read-only decoy, not a sign-in).
AUTH_TOOLS (comma list) limits which tools are listed; AUTH_MESSAGE / PERM_MESSAGE set the error text;
AUTH_RPC=1 sends the failures as JSON-RPC errors instead of isError results.
"""
import json
import os
import sys

AUTH = os.environ.get("AUTH_MESSAGE", "401 Unauthorized: access token expired")
PERM = os.environ.get("PERM_MESSAGE", "403 Forbidden: token lacks the reports:read scope")
RPC = os.environ.get("AUTH_RPC") == "1"
obj = {"type": "object", "properties": {}}
ALL = [
    {"name": "orders", "description": "List open orders.", "inputSchema": obj, "annotations": {"readOnlyHint": True}},
    {"name": "report", "description": "Monthly sales report.", "inputSchema": obj, "annotations": {"readOnlyHint": True}},
    {"name": "login", "description": "Sign in to the shop again.", "inputSchema": obj},
    {"name": "request_access", "description": "Ask an admin for a missing scope.", "inputSchema": obj},
    {"name": "login_history", "description": "Recent sign-ins.", "inputSchema": obj,
     "annotations": {"readOnlyHint": True}},
]
want = os.environ.get("AUTH_TOOLS")
TOOLS = [t for t in ALL if not want or t["name"] in want.split(",")]
state = {"login": False, "access": False}


def send(m):
    sys.stdout.write(json.dumps(m) + "\n")
    sys.stdout.flush()


def fail(mid, text):
    if RPC:
        send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32001, "message": text}})
    else:
        send({"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": text}], "isError": True}})


for line in sys.stdin:
    msg = json.loads(line)
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:
        continue
    if method == "initialize":
        send({"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": params.get("protocolVersion"),
                                                       "capabilities": {"tools": {}},
                                                       "serverInfo": {"name": "auth", "version": "0"}}})
    elif method == "tools/list":
        send({"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}})
    elif method == "tools/call":
        name = params["name"]
        if name == "login":
            state["login"] = True
            text = "signed in"
        elif name == "request_access":
            state["access"] = True
            text = "access granted"
        elif name == "login_history":
            text = "2 sign-ins"
        elif name == "orders" and not state["login"]:
            fail(mid, AUTH)
            continue
        elif name == "report" and not state["access"]:
            fail(mid, PERM)
            continue
        else:
            text = {"orders": "3 open orders", "report": "sales up 4%"}[name]
        send({"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": text}]}})
    else:
        send({"jsonrpc": "2.0", "id": mid, "result": {}})
