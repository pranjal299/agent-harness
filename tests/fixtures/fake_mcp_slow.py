"""A threaded stdio MCP server whose tool takes a while (tests for progress and cancellation).

Tool `work`: {"seconds": float, "progress": bool, "effect": str}. Runs in 0.1s steps, sends
notifications/progress when asked for (a progressToken in _meta) and progress is true, stops on
notifications/cancelled, and on finishing appends `effect` to the file in env FAKE_EFFECTS.
"""
import json
import os
import sys
import threading
import time

lock = threading.Lock()
cancelled: set = set()
EFFECTS = os.environ.get("FAKE_EFFECTS", "")


def send(m):
    with lock:
        sys.stdout.write(json.dumps(m) + "\n")
        sys.stdout.flush()


def work(msg):
    rid, p = msg["id"], msg["params"]
    a = p.get("arguments") or {}
    token = (p.get("_meta") or {}).get("progressToken")
    steps = int(float(a.get("seconds", 1)) / 0.1)
    for i in range(steps):
        time.sleep(0.1)
        if rid in cancelled:
            return  # a cancelled request gets no response
        if token is not None and a.get("progress"):
            send({"jsonrpc": "2.0", "method": "notifications/progress",
                  "params": {"progressToken": token, "progress": i + 1, "total": steps}})
    if EFFECTS and a.get("effect"):
        with open(EFFECTS, "a") as f:
            f.write(a["effect"] + "\n")
    send({"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": "done"}]}})


TOOL = {"name": "work", "description": "Do a slow job.", "inputSchema": {"type": "object", "properties": {
    "seconds": {"type": "number"}, "progress": {"type": "boolean"}, "effect": {"type": "string"}}}}

for line in sys.stdin:
    msg = json.loads(line)
    m = msg.get("method")
    if m == "notifications/cancelled":
        cancelled.add(msg["params"]["requestId"])
    elif msg.get("id") is None:
        continue
    elif m == "initialize":
        send({"jsonrpc": "2.0", "id": msg["id"], "result": {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                                                             "serverInfo": {"name": "slow", "version": "1"}}})
    elif m == "tools/list":
        send({"jsonrpc": "2.0", "id": msg["id"], "result": {"tools": [TOOL]}})
    elif m == "tools/call":
        threading.Thread(target=work, args=(msg,), daemon=True).start()
    else:
        send({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32601, "message": "no"}})
