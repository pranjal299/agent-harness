"""A stdio MCP server whose tool returns large structured results (tools round 46)."""
import json
import os
import sys

LOG = os.environ.get("FAKE_LOG")
N = int(os.environ.get("FAKE_N", "40"))
NO_STRUCT = bool(os.environ.get("FAKE_NO_STRUCT"))

ISSUE = {"type": "object", "properties": {
    "number": {"type": "integer"}, "title": {"type": "string"}, "state": {"type": "string"},
    "labels": {"type": "array", "items": {"type": "string"}}, "body": {"type": "string"},
    "author": {"type": "object", "properties": {"login": {"type": "string"}, "id": {"type": "integer"},
                                               "avatar_url": {"type": "string"}}},
    "created_at": {"type": "string"}, "updated_at": {"type": "string"}, "comments": {"type": "integer"},
    "url": {"type": "string"}, "html_url": {"type": "string"}, "milestone": {"type": "string"},
    "reactions": {"type": "object", "properties": {"plus1": {"type": "integer"}, "heart": {"type": "integer"}}},
    "node_id": {"type": "string"}}}
TOOLS = [{"name": "list_issues", "description": "List issues in the tracker.",
          "inputSchema": {"type": "object", "properties": {"state": {"type": "string"}}},
          "outputSchema": {"type": "object", "properties": {"items": {"type": "array", "items": ISSUE},
                                                           "total": {"type": "integer"}}, "required": ["items"]},
          "annotations": {"readOnlyHint": True, "idempotentHint": True}},
         {"name": "plain", "description": "A tool without an output schema.",
          "inputSchema": {"type": "object", "properties": {}}, "annotations": {"readOnlyHint": True}}]


def issue(i):
    return {"number": i, "title": f"Issue {i}: {'checkout' if i % 3 == 0 else 'search'} is slow",
            "state": "open" if i % 4 else "closed", "labels": ["bug"] if i % 2 else ["feature", "ui"],
            "body": ("Steps to reproduce: open the page, wait, observe the spinner. " * 4).strip(),
            "author": {"login": f"user{i}", "id": 1000 + i, "avatar_url": f"https://avatars.example/u/{1000 + i}"},
            "created_at": "2026-11-01T10:00:00Z", "updated_at": "2026-12-01T10:00:00Z", "comments": i % 7,
            "url": f"https://api.example/repos/acme/app/issues/{i}", "html_url": f"https://example/acme/app/issues/{i}",
            "milestone": "v2.1", "reactions": {"plus1": i % 5, "heart": i % 2}, "node_id": f"I_kwDOAbc{i:06d}"}


for line in sys.stdin:
    msg = json.loads(line)
    mid = msg.get("id")
    if mid is None:
        continue
    m = msg.get("method")
    if m == "initialize":
        r = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "tracker"}}
    elif m == "tools/list":
        r = {"tools": TOOLS}
    elif m == "tools/call":
        p = msg["params"]
        if LOG:
            with open(LOG, "a") as f:
                f.write(json.dumps(p) + "\n")
        if p["name"] == "plain":
            r = {"content": [{"type": "text", "text": "plain text result"}]}
        else:
            sc = {"items": [issue(i) for i in range(1, N + 1)], "total": N}
            r = {"content": [{"type": "text", "text": json.dumps(sc)}]}
            if not NO_STRUCT:
                r["structuredContent"] = sc
    else:
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "nf"}}) + "\n")
        sys.stdout.flush()
        continue
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": r}) + "\n")
    sys.stdout.flush()
