"""A stdio MCP server that answers long calls with SEP-2663 task handles when the client offers the extension.

Tool `build`: {"seconds": float, "effect": str, "outcome": "ok"|"fail"|"input"|"cancelled"}.
- client offered io.modelcontextprotocol/tasks: returns a task handle at once and runs the job in a thread;
  tasks/get reports working, then completed / failed / input_required / cancelled; tasks/cancel stops it.
- client did not: runs the job before answering, so the client's request timeout applies.
On finishing a job (outcome ok), appends `effect` to the file in env FAKE_EFFECTS, so tests can count runs.
Env FAKE_POLL_MS sets pollIntervalMs (default 100); FAKE_TTL_MS sets ttlMs (default none).
FAKE_FAIL_MESSAGE (tools round 71) replaces the failure message and the input_required status message.
"""
import json
import os
import sys
import threading
import time
from datetime import datetime, timezone

EXT = "io.modelcontextprotocol/tasks"
lock = threading.Lock()
EFFECTS = os.environ.get("FAKE_EFFECTS", "")
POLL = int(os.environ.get("FAKE_POLL_MS", "100"))
TTL = int(os.environ["FAKE_TTL_MS"]) if os.environ.get("FAKE_TTL_MS") else None
FAIL = os.environ.get("FAKE_FAIL_MESSAGE", "")
tasks: dict = {}
counter = [0]


def send(m):
    with lock:
        sys.stdout.write(json.dumps(m) + "\n")
        sys.stdout.flush()


def now():
    return datetime.now(timezone.utc).isoformat()


def run_job(a, should_stop=lambda: False):
    for _ in range(int(float(a.get("seconds", 0.3)) / 0.05)):
        time.sleep(0.05)
        if should_stop():
            return "cancelled"
    out = a.get("outcome", "ok")
    if out == "ok" and EFFECTS and a.get("effect"):
        with open(EFFECTS, "a") as f:
            f.write(a["effect"] + "\n")
    return out


def task_view(tid):
    t = tasks[tid]
    v = {"taskId": tid, "status": t["status"], "createdAt": t["created"], "lastUpdatedAt": now(),
         "ttlMs": TTL, "pollIntervalMs": POLL}
    if t["status"] == "completed":
        v["result"] = {"content": [{"type": "text", "text": f"built {t['args'].get('effect', '')}"}]}
    elif t["status"] == "failed":
        v["error"] = {"code": -32603, "message": FAIL or "compiler crashed"}
    elif t["status"] == "input_required":
        v["statusMessage"] = FAIL or "which branch?"
        v["inputRequests"] = {"q1": {"method": "elicitation/create", "params": {"message": "Which branch?"}}}
    return v


def background(tid):
    t = tasks[tid]
    out = run_job(t["args"], lambda: t["cancel"])
    t["status"] = {"ok": "completed", "fail": "failed", "input": "input_required",
                   "cancelled": "cancelled"}[out]


def sync_call(msg):
    out = run_job(msg["params"].get("arguments") or {})
    if out == "fail":
        send({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32603, "message": FAIL or "compiler crashed"}})
    else:
        send({"jsonrpc": "2.0", "id": msg["id"], "result": {"content": [{"type": "text", "text": "built"}]}})


TOOL = {"name": "build", "description": "Run a slow build.", "inputSchema": {"type": "object", "properties": {
    "seconds": {"type": "number"}, "effect": {"type": "string"}, "outcome": {"type": "string"}}}}

for line in sys.stdin:
    msg = json.loads(line)
    m, rid = msg.get("method"), msg.get("id")
    if rid is None:
        continue
    p = msg.get("params") or {}
    if m == "initialize":
        send({"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2025-06-18",
              "capabilities": {"tools": {}, "extensions": {EXT: {}}}, "serverInfo": {"name": "tasks", "version": "1"}}})
    elif m == "tools/list":
        send({"jsonrpc": "2.0", "id": rid, "result": {"tools": [TOOL]}})
    elif m == "tools/call":
        caps = ((p.get("_meta") or {}).get("io.modelcontextprotocol/clientCapabilities") or {}).get("extensions") or {}
        if EXT in caps:
            counter[0] += 1
            tid = f"task-{counter[0]}"
            tasks[tid] = {"status": "working", "args": p.get("arguments") or {}, "cancel": False, "created": now()}
            threading.Thread(target=background, args=(tid,), daemon=True).start()
            send({"jsonrpc": "2.0", "id": rid, "result": {"resultType": "task", **task_view(tid)}})
        else:
            threading.Thread(target=sync_call, args=(msg,), daemon=True).start()
    elif m == "tasks/get":
        tid = p.get("taskId")
        if tid not in tasks:
            send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32602, "message": "unknown task"}})
        else:
            send({"jsonrpc": "2.0", "id": rid, "result": {"resultType": "complete", **task_view(tid)}})
    elif m == "tasks/cancel":
        if p.get("taskId") in tasks:
            tasks[p["taskId"]]["cancel"] = True
        send({"jsonrpc": "2.0", "id": rid, "result": {"resultType": "complete"}})
    else:
        send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "no"}})
