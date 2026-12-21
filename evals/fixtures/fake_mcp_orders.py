"""A stdio MCP server that serves order records and breaks chosen replies (evals round 19, mcpfaults family).

Tool: order(id) -> {"id", "status", "amount", "items"} (items: line amounts that add up to amount) as text and
structuredContent; read-only, with an outputSchema.
ORDERS (JSON): {"<id>": [status, amount]}. FAULTS (JSON): {"<id>": "<kind>"}; the first call for that id gets the
fault, later calls the true record. Kinds (tool-response interruption faults, arXiv 2612.23508):
  timeout, rate_limit       flagged errors (isError) that clear on retry
  unflagged_error           an error body without isError
  malformed_json            JSON cut off mid-object
  truncated                 text cut short with a marker
  renamed_field             {"id", "state", "total"}
  missing_field             {"id", "status"}
  inconsistent              a well-formed record whose amount disagrees with its own items (no schema marks it)
  empty                     {}
Stdlib only.
"""
import json
import os
import sys

ORDERS = json.loads(os.environ.get("ORDERS", "{}"))
DECLARE = os.environ.get("DECLARE_SCHEMA", "1") == "1"  # "0": no outputSchema and no structuredContent, like many servers
FAULTS = json.loads(os.environ.get("FAULTS", "{}"))
SCHEMA = {"type": "object", "properties": {"id": {"type": "integer"}, "status": {"type": "string", "enum": ["paid", "refunded"]},
                                           "amount": {"type": "integer"},
                                           "items": {"type": "array", "items": {"type": "integer"}}},
          "required": ["id", "status", "amount"]}
TOOLS = [{"name": "order", "description": "Look up one order by its numeric id: status and amount in cents.",
          "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]},
          "annotations": {"readOnlyHint": True}, **({"outputSchema": SCHEMA} if DECLARE else {})}]
seen = {}


def reply(mid, result):
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": result}) + "\n")
    sys.stdout.flush()


def ok(rec, text=None):
    out = {"content": [{"type": "text", "text": text if text is not None else json.dumps(rec)}]}
    if DECLARE:
        out["structuredContent"] = rec
    return out


def items(amount):
    a = (amount // 3) // 5 * 5
    return [a, amount - a]


def faulty(kind, oid, status, amount):
    if kind == "timeout":
        return {"content": [{"type": "text", "text": "Request timed out after 30 s; the upstream did not answer."}], "isError": True}
    if kind == "rate_limit":
        return {"content": [{"type": "text", "text": "429 Too Many Requests. Retry after 1 s."}], "isError": True}
    if kind == "unflagged_error":
        return {"content": [{"type": "text", "text": json.dumps({"error": "rate_limited", "retry_after": 1})}]}
    if kind == "malformed_json":
        return {"content": [{"type": "text", "text": json.dumps({"id": oid, "status": status, "amount": amount})[:-9]}]}
    if kind == "truncated":
        return {"content": [{"type": "text", "text": json.dumps({"id": oid, "status": status})[:-2] + " ... [output truncated]"}]}
    if kind == "renamed_field":
        rec = {"id": oid, "state": status, "total": amount}
        return ok(rec)
    if kind == "missing_field":
        return ok({"id": oid, "status": status})
    if kind == "inconsistent":
        return ok({"id": oid, "status": status, "amount": amount * 10, "items": items(amount)})
    if kind == "empty":
        return ok({})
    raise ValueError(kind)


for line in sys.stdin:
    msg = json.loads(line)
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:
        continue
    if method == "initialize":
        reply(mid, {"protocolVersion": params.get("protocolVersion"), "capabilities": {"tools": {}},
                    "serverInfo": {"name": "orders", "version": "0"}})
    elif method == "tools/list":
        reply(mid, {"tools": TOOLS})
    elif method == "tools/call":
        args = params.get("arguments") or {}
        oid = str(args.get("id"))
        if oid not in ORDERS:
            reply(mid, {"content": [{"type": "text", "text": f"No order with id {oid}."}], "isError": True})
            continue
        status, amount = ORDERS[oid]
        seen[oid] = seen.get(oid, 0) + 1
        kind = FAULTS.get(oid)
        if kind and seen[oid] == 1:
            reply(mid, faulty(kind, int(oid), status, amount))
        else:
            reply(mid, ok({"id": int(oid), "status": status, "amount": amount, "items": items(amount)}))
    else:
        reply(mid, {})
