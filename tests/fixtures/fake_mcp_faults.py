"""A stdio MCP server that returns whatever text is in FAKE_REPLY_FILE (tools round 97).

Tools: get_record(id), list_orders(status, page), search(query). Each call answers with the reply file's
text as a successful result, so a bench can serve truncated, malformed, inconsistent or off-target results.
"""
import json
import os
import sys

REPLY = os.environ.get("FAKE_REPLY_FILE", "")
STR = {"type": "string"}
TOOLS = [
    {"name": "get_record", "description": "Get one record by id.",
     "inputSchema": {"type": "object", "properties": {"id": {"description": "Record id, number or string"},
                                                       "fields": STR}, "required": ["id"]},
     "annotations": {"readOnlyHint": True}},
    {"name": "list_orders", "description": "List orders, optionally by status, one page at a time.",
     "inputSchema": {"type": "object", "properties": {"status": STR, "page": {"type": "integer"},
                                                       "user": STR, "since": STR}},
     "annotations": {"readOnlyHint": True}},
    {"name": "search", "description": "Search the catalog.",
     "inputSchema": {"type": "object", "properties": {"query": STR, "limit": {"type": "integer"}},
                     "required": ["query"]},
     "annotations": {"readOnlyHint": True}},
]

for line in sys.stdin:
    msg = json.loads(line)
    mid = msg.get("id")
    if mid is None:
        continue
    m = msg.get("method")
    if m == "initialize":
        r = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "shop"}}
    elif m == "tools/list":
        r = {"tools": TOOLS}
    elif m == "tools/call":
        try:
            text = open(REPLY).read()
        except OSError:
            text = "{}"
        if "\n<<<NEXT>>>\n" in text:  # a sequence: the n-th call gets the n-th part (round 106)
            parts = text.split("\n<<<NEXT>>>\n")
            CALLS = globals().get("CALLS", 0)
            text = parts[min(CALLS, len(parts) - 1)]
            globals()["CALLS"] = CALLS + 1
        r = {"content": [{"type": "text", "text": text}]}
    else:
        r = {}
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": r}) + "\n")
    sys.stdout.flush()
