"""A stdio MCP server whose calls fail temporarily (tools round 65). Stdlib only.

Tools: price (read-only), quota (read-only, says how long to wait), post (writes a line to FLAKY_LOG),
log (read-only, returns FLAKY_LOG; never fails, used as the check in tools round 66).
Each tool fails its first FLAKY_FAILS calls (default 1) with FLAKY_MESSAGE (default a 503).
FLAKY_PLAN (JSON) overrides per call: {"price:A1": [2, false]} fails price(sku=A1) twice; for post the second
value says whether a failed call still wrote its line (the effect landed but the reply was an error).
"""
import json
import os
import sys

FAILS = int(os.environ.get("FLAKY_FAILS", "1"))
MESSAGE = os.environ.get("FLAKY_MESSAGE", "HTTP 503 Service Unavailable: upstream temporarily unavailable")
LOG = os.environ.get("FLAKY_LOG", "")
TOOLS = [
    {"name": "price", "description": "Current price of a product by its SKU.",
     "inputSchema": {"type": "object", "properties": {"sku": {"type": "string"}}, "required": ["sku"]},
     "annotations": {"readOnlyHint": True}},
    {"name": "quota", "description": "Remaining API quota.",
     "inputSchema": {"type": "object", "properties": {}}, "annotations": {"readOnlyHint": True}},
    {"name": "post", "description": "Post a line to the team log.",
     "inputSchema": {"type": "object", "properties": {"line": {"type": "string"}}, "required": ["line"]},
     "annotations": {"readOnlyHint": False, "idempotentHint": False}},
    {"name": "log", "description": "Read the team log.",
     "inputSchema": {"type": "object", "properties": {}}, "annotations": {"readOnlyHint": True}},
]
PLAN = json.loads(os.environ.get("FLAKY_PLAN", "null") or "null")
seen = {}


def reply(mid, result):
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": result}) + "\n")
    sys.stdout.flush()


for line in sys.stdin:
    msg = json.loads(line)
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:
        continue
    if method == "initialize":
        reply(mid, {"protocolVersion": params.get("protocolVersion"), "capabilities": {"tools": {}},
                    "serverInfo": {"name": "flaky", "version": "0"}})
    elif method == "tools/list":
        reply(mid, {"tools": TOOLS})
    elif method == "tools/call":
        name, args = params["name"], params.get("arguments") or {}
        if name == "log":
            body = open(LOG).read() if LOG and os.path.exists(LOG) else ""
            reply(mid, {"content": [{"type": "text", "text": body or "(empty)"}]})
            continue
        key = f"{name}:{next(iter(args.values()), '')}" if PLAN is not None else name
        seen[key] = seen.get(key, 0) + 1
        fails, lands = (PLAN.get(key, [0, False]) if PLAN is not None else [FAILS, True])
        failing = seen[key] <= fails
        if name == "post" and LOG and (not failing or lands):
            with open(LOG, "a") as f:
                f.write(args.get("line", "") + "\n")
        if failing:
            text = "429 Too Many Requests. Retry after 30 s." if name == "quota" else MESSAGE
            reply(mid, {"content": [{"type": "text", "text": text}], "isError": True})
            continue
        text = {"price": f"{args.get('sku')}: $19.99", "quota": "quota: 120 calls left", "post": "posted"}[name]
        reply(mid, {"content": [{"type": "text", "text": text}]})
    else:
        reply(mid, {})
