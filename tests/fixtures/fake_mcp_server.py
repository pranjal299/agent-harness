"""A tiny stdio MCP server for tests (stdlib only)."""
import json
import sys

TOOLS = [
    {"name": "add", "description": "Add two integers.",
     "inputSchema": {"type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                     "required": ["a", "b"], "additionalProperties": False},
     "annotations": {"readOnlyHint": True, "idempotentHint": True}},
    {"name": "fail", "description": "Always reports a tool error.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "big", "description": "Returns n lines of text.",
     "inputSchema": {"type": "object", "properties": {"n": {"type": "integer"}}, "required": ["n"]},
     "annotations": {"readOnlyHint": True}},
]


def send(msg):
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()


for line in sys.stdin:
    msg = json.loads(line)
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:
        continue
    if method == "initialize":
        send({"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": params.get("protocolVersion"), "capabilities": {"tools": {}},
            "serverInfo": {"name": "fake", "version": "0"}, "instructions": "test server"}})
    elif method == "tools/list":
        page = 0 if not params.get("cursor") else int(params["cursor"])
        chunk = TOOLS[page * 2:(page + 1) * 2]
        res = {"tools": chunk}
        if (page + 1) * 2 < len(TOOLS):
            res["nextCursor"] = str(page + 1)
        send({"jsonrpc": "2.0", "id": mid, "result": res})
    elif method == "tools/call":
        name, a = params["name"], params.get("arguments", {})
        if name == "add":
            send({"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": str(a["a"] + a["b"])}],
                "structuredContent": {"sum": a["a"] + a["b"]}}})
        elif name == "fail":
            send({"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": "disk is full"}], "isError": True}})
        elif name == "big":
            send({"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": "\n".join(f"line {i}" for i in range(a["n"]))}]}})
        else:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"Unknown tool: {name}"}})
    else:
        send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "not found"}})
