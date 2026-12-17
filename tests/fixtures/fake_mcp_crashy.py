"""A stdio MCP server that crashes on purpose (tools round 62). Stdlib only.

Tools: lookup (read-only, idempotent), append (writes a line to CRASHY_LOG; not safe to repeat).
CRASHY_STATE is a file counting tools/call across restarts. CRASHY_MODE:
  between: exit right after answering call number CRASHY_AT
  midcall: on call number CRASHY_AT, do the work, then exit without answering
  loop:    exit during every initialize after the first start (a crash loop)
"""
import json
import os
import sys

STATE = os.environ.get("CRASHY_STATE", "")
LOG = os.environ.get("CRASHY_LOG", "")
MODE = os.environ.get("CRASHY_MODE", "")
AT = int(os.environ.get("CRASHY_AT", "2"))
TOOLS = [
    {"name": "lookup", "description": "Look up the value stored under a key.",
     "inputSchema": {"type": "object", "properties": {"key": {"type": "string"}}, "required": ["key"]},
     "annotations": {"readOnlyHint": True, "idempotentHint": True}},
    {"name": "append", "description": "Append a line to the shared log.",
     "inputSchema": {"type": "object", "properties": {"line": {"type": "string"}}, "required": ["line"]},
     "annotations": {"readOnlyHint": False, "idempotentHint": False, "destructiveHint": False}},
]


def bump(kind):
    data = {}
    if STATE and os.path.exists(STATE):
        with open(STATE) as f:
            data = json.load(f)
    data[kind] = data.get(kind, 0) + 1
    if STATE:
        with open(STATE, "w") as f:
            json.dump(data, f)
    return data[kind]


def reply(mid, result):
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": result}) + "\n")
    sys.stdout.flush()


for line in sys.stdin:
    msg = json.loads(line)
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:
        continue
    if method == "initialize":
        starts = bump("starts")
        if MODE == "loop" and starts > 1:
            sys.stderr.write("fatal: config is corrupt\n")
            sys.stderr.flush()
            os._exit(3)
        reply(mid, {"protocolVersion": params.get("protocolVersion"), "capabilities": {"tools": {}},
                    "serverInfo": {"name": "crashy", "version": "0"}})
    elif method == "tools/list":
        reply(mid, {"tools": TOOLS})
    elif method == "tools/call":
        n = bump("calls")
        name, args = params["name"], params.get("arguments") or {}
        if name == "append":
            with open(LOG, "a") as f:
                f.write(args["line"] + "\n")
            text = "appended"
        else:
            text = f"value of {args.get('key')} is 42"
        if MODE == "midcall" and n == AT:
            sys.stderr.write("Segmentation fault\n")
            sys.stderr.flush()
            os._exit(139)
        reply(mid, {"content": [{"type": "text", "text": text}]})
        if MODE in ("between", "loop") and n == AT:
            sys.stderr.write("out of memory\n")
            sys.stderr.flush()
            os._exit(137)
    else:
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "no"}}) + "\n")
        sys.stdout.flush()
