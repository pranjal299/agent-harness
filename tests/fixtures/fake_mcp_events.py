"""A stdio MCP server offering the Events extension (SEP-3415) in poll mode.

Env:
- FAKE_EVENTS        JSON list of {"at": seconds after start, "name": str, "data": {...}, "id": optional str}
- FAKE_NEXT_POLL_MS  nextPollMs on poll results (default 200)
- FAKE_RETAIN        keep only the newest N events; an older cursor gets truncated: true (default 1000)
- FAKE_OVERLAP       "1": each poll with a cursor also re-sends the last event before it (at-least-once delivery)
- FAKE_NO_EXT        "1": do not advertise the extension
- FAKE_LOG           append each request (method, and name for events/*) to this file

Event types: ci.finished (data: {status, run}), mail.received (data: {from, subject}); both poll only.
Tool ci_status answers "running" until a ci.finished event has occurred, then that event's status.
events/poll without the client capability in _meta is refused with -32602, so tests see it is sent.
"""
import json
import os
import sys
import time

EXT = "io.modelcontextprotocol/events"
START = time.monotonic()
PLAN = sorted(json.loads(os.environ.get("FAKE_EVENTS", "[]")), key=lambda e: e["at"])
NEXT = int(os.environ.get("FAKE_NEXT_POLL_MS", "200"))
RETAIN = int(os.environ.get("FAKE_RETAIN", "1000"))
OVERLAP = os.environ.get("FAKE_OVERLAP") == "1"
LOG = os.environ.get("FAKE_LOG", "")
TYPES = [
    {"name": "ci.finished", "description": "Fires when a CI run finishes.", "delivery": ["poll"],
     "inputSchema": {"type": "object", "properties": {"branch": {"type": "string"}}},
     "payloadSchema": {"type": "object", "properties": {"status": {"type": "string"}, "run": {"type": "integer"}}}},
    {"name": "mail.received", "description": "Fires when an email arrives.", "delivery": ["poll"],
     "inputSchema": {"type": "object", "properties": {}},
     "payloadSchema": {"type": "object", "properties": {"from": {"type": "string"}, "subject": {"type": "string"}}}},
]
log_: list[dict] = []  # occurred events, each with "seq"
pending = list(PLAN)


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def advance():
    elapsed = time.monotonic() - START
    while pending and pending[0]["at"] <= elapsed:
        e = pending.pop(0)
        seq = len(log_) + 1 if not log_ else log_[-1]["seq"] + 1
        log_.append({"seq": seq, "eventId": e.get("id") or f"ev{seq}", "name": e["name"], "timestamp": now_iso(),
                     "data": e.get("data", {})})
    del log_[:max(0, len(log_) - RETAIN)]


def last_seq():
    return log_[-1]["seq"] if log_ else 0


def send(m):
    sys.stdout.write(json.dumps(m) + "\n")
    sys.stdout.flush()


def ok(mid, r):
    send({"jsonrpc": "2.0", "id": mid, "result": r})


def err(mid, code, msg):
    send({"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": msg}})


for line in sys.stdin:
    msg = json.loads(line)
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:
        continue
    advance()
    if LOG and method != "initialize":
        with open(LOG, "a") as f:
            f.write((method + " " + str(params.get("name", ""))).strip() + "\n")
    if method == "initialize":
        ext = {} if os.environ.get("FAKE_NO_EXT") == "1" else {EXT: {"listChanged": False}}
        ok(mid, {"protocolVersion": params.get("protocolVersion"), "capabilities": {"tools": {}, "extensions": ext},
                 "serverInfo": {"name": "fake-events", "version": "0"}})
    elif method == "tools/list":
        ok(mid, {"tools": [{"name": "ci_status", "description": "Status of the latest CI run.",
                            "inputSchema": {"type": "object", "properties": {}},
                            "annotations": {"readOnlyHint": True, "idempotentHint": True}}]})
    elif method == "tools/call":
        done = [e for e in log_ if e["name"] == "ci.finished"]
        ok(mid, {"content": [{"type": "text", "text": done[-1]["data"].get("status", "done") if done else "running"}]})
    elif method == "events/list":
        ok(mid, {"resultType": "complete", "events": TYPES})
    elif method == "events/poll":
        caps = ((params.get("_meta") or {}).get("io.modelcontextprotocol/clientCapabilities") or {})
        if EXT not in (caps.get("extensions") or {}):
            err(mid, -32602, "client did not declare the events extension")
            continue
        name = params.get("name")
        if name not in {t["name"] for t in TYPES}:
            err(mid, -32023, f"Unknown event: {name}")
            continue
        cur = params.get("cursor")
        if cur is None:
            ok(mid, {"resultType": "complete", "events": [], "cursor": str(last_seq()), "truncated": False,
                     "hasMore": False, "nextPollMs": NEXT})
            continue
        after = int(cur)
        oldest = log_[0]["seq"] if log_ else last_seq() + 1
        truncated = after + 1 < oldest and bool(log_)
        mine = [e for e in log_ if e["name"] == name]
        new = [e for e in mine if e["seq"] > after]
        if OVERLAP:
            before = [e for e in mine if e["seq"] <= after]
            new = before[-1:] + new
        cap = int(params.get("maxEvents") or 50)
        page, more = new[:cap], len(new) > cap
        cursor = str(page[-1]["seq"] if page and more else last_seq())
        ok(mid, {"resultType": "complete", "events": [{k: v for k, v in e.items() if k != "seq"} for e in page],
                 "cursor": cursor, "truncated": truncated, "hasMore": more, "nextPollMs": NEXT})
    else:
        err(mid, -32601, "not found")
