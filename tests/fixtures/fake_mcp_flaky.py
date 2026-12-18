"""A stdio MCP server whose calls fail temporarily (tools round 65). Stdlib only.

Tools: price (read-only), quota (read-only, says how long to wait), post (writes a line to FLAKY_LOG),
log (read-only, returns FLAKY_LOG; never fails, used as the check in tools round 66).
Each tool fails its first FLAKY_FAILS calls (default 1) with FLAKY_MESSAGE (default a 503).
FLAKY_PLAN (JSON) overrides per call: {"price:A1": [2, false]} fails price(sku=A1) twice; for post the second
value says whether a failed call still wrote its line (the effect landed but the reply was an error).
FLAKY_RPC=1 (tools round 71) sends failures as JSON-RPC errors carrying FLAKY_MESSAGE instead of isError results.
FLAKY_UNFLAGGED=1 (tools round 83) sends failures as normal results without isError.
FLAKY_LAG (JSON weights, tools round 70) makes the log eventually consistent: each written line stays out of
`log` replies for k reads, k drawn with these weights for 0, 1, 2, ... (FLAKY_SEED seeds the draw).
"""
import json
import os
import random
import sys

FAILS = int(os.environ.get("FLAKY_FAILS", "1"))
MESSAGE = os.environ.get("FLAKY_MESSAGE", "HTTP 503 Service Unavailable: upstream temporarily unavailable")
LOG = os.environ.get("FLAKY_LOG", "")
RPC = os.environ.get("FLAKY_RPC") == "1"
UNFLAGGED = os.environ.get("FLAKY_UNFLAGGED") == "1"  # round 83: failures come back without isError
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
LAG = json.loads(os.environ.get("FLAKY_LAG", "null") or "null")
rng = random.Random(int(os.environ.get("FLAKY_SEED", "0")))
hidden = []  # [line, reads it stays hidden for]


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
            if hidden:
                rows = body.splitlines()
                for h in hidden:
                    if h[1] > 0 and h[0] in rows:
                        rows.remove(h[0])
                    h[1] -= 1
                hidden[:] = [h for h in hidden if h[1] > 0]
                body = "".join(r + "\n" for r in rows)
            reply(mid, {"content": [{"type": "text", "text": body or "(empty)"}]})
            continue
        key = f"{name}:{next(iter(args.values()), '')}" if PLAN is not None else name
        seen[key] = seen.get(key, 0) + 1
        fails, lands = (PLAN.get(key, [0, False]) if PLAN is not None else [FAILS, True])
        failing = seen[key] <= fails
        if name == "post" and LOG and (not failing or lands):
            with open(LOG, "a") as f:
                f.write(args.get("line", "") + "\n")
            if LAG:
                k = rng.choices(range(len(LAG)), LAG)[0]
                if k:
                    hidden.append([args.get("line", ""), k])
        if failing:
            text = "429 Too Many Requests. Retry after 30 s." if name == "quota" else MESSAGE
            if RPC:
                sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid,
                                             "error": {"code": -32000, "message": text}}) + "\n")
                sys.stdout.flush()
                continue
            reply(mid, {"content": [{"type": "text", "text": text}]} if UNFLAGGED
                  else {"content": [{"type": "text", "text": text}], "isError": True})
            continue
        text = {"price": f"{args.get('sku')}: $19.99", "quota": "quota: 120 calls left", "post": "posted"}[name]
        reply(mid, {"content": [{"type": "text", "text": text}]})
    else:
        reply(mid, {})
