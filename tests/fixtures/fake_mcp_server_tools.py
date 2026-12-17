"""Tool logic shared by the stdio and HTTP test MCP servers."""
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

STATS_TOOL = {"name": "stats", "description": "Mean of a list of numbers; mode=bad breaks the declared output shape.",
     "inputSchema": {"type": "object", "properties": {"xs": {"type": "array", "items": {"type": "number"}},
                                                     "mode": {"type": "string"}}, "required": ["xs"]},
     "outputSchema": {"type": "object", "properties": {"mean": {"type": "number"}, "n": {"type": "integer"}},
                      "required": ["mean", "n"]}}


def handle(msg: dict) -> dict:
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": params.get("protocolVersion"), "capabilities": {"tools": {}},
            "serverInfo": {"name": "fake", "version": "0"}, "instructions": "test server"}}
    if method == "tools/list":
        page = 0 if not params.get("cursor") else int(params["cursor"])
        res = {"tools": TOOLS[page * 2:(page + 1) * 2]}
        if (page + 1) * 2 < len(TOOLS):
            res["nextCursor"] = str(page + 1)
        return {"jsonrpc": "2.0", "id": mid, "result": res}
    if method == "tools/call":
        name, a = params["name"], params.get("arguments", {})
        if name == "add":
            return {"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": str(a["a"] + a["b"])}],
                "structuredContent": {"sum": a["a"] + a["b"]}}}
        if name == "stats":
            xs = a["xs"]
            sc = {"mean": sum(xs) / len(xs), "n": len(xs)} if a.get("mode") != "bad" else {"mean": "n/a"}
            return {"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": json.dumps(sc)}], "structuredContent": sc}}
        if name == "fail":
            return {"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": "disk is full"}], "isError": True}}
        if name == "big":
            return {"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": "\n".join(f"line {i}" for i in range(a["n"]))}]}}
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"Unknown tool: {name}"}}
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "not found"}}
