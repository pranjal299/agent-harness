"""A stdio MCP server that puts SEP-2549 cache hints (ttlMs, cacheScope) on its list and read results.

Env:
- FAKE_TTL_MS      ttlMs on tools/list pages; one value, or one per page ("60000,0,60000"); "neg" sends -5.
                   Unset: no ttlMs at all (an older server).
- FAKE_RES_TTL_MS  ttlMs on resources/list, resources/templates/list and resources/read.
- FAKE_SCOPE       cacheScope to send (default public); "omit" leaves it out.
- FAKE_LISTCHANGED "1": advertise tools.listChanged and send notifications/tools/list_changed on a change.
- FAKE_LOG         append each request's method (and uri or cursor) to this file, one per line.
- FAKE_DELAY_MS    wait this long before answering a list or read request (a remote server's round trip).

Tools (two per tools/list page):
- ping       answers pong
- add_tool   adds tool `extra` to the list (silently unless FAKE_LISTCHANGED)
- edit_doc   changes docs://a and sends notifications/resources/updated for it
- stall      from now on, list and read requests get no answer (the server looks down)
- rotate     changes the cursor tokens, so an old cursor is refused with -32602 Invalid cursor
- drop_ping  removes ping from the list silently; a later ping call gets -32602 Unknown tool
"""
import json
import os
import sys
import time

TTLS = os.environ.get("FAKE_TTL_MS")
RES_TTL = os.environ.get("FAKE_RES_TTL_MS")
SCOPE = os.environ.get("FAKE_SCOPE", "public")
LISTCHANGED = os.environ.get("FAKE_LISTCHANGED") == "1"
LOG = os.environ.get("FAKE_LOG", "")
DELAY = float(os.environ.get("FAKE_DELAY_MS", "0")) / 1000.0


def tool(name, desc):
    return {"name": name, "description": desc, "inputSchema": {"type": "object", "properties": {}}}


tools = [tool("ping", "Answer pong."), tool("add_tool", "Add a tool."), tool("edit_doc", "Edit docs://a."),
         tool("stall", "Stop answering list requests."), tool("rotate", "Change cursor tokens."),
         tool("drop_ping", "Remove the ping tool.")]
docs = {"docs://a": "version 1", "docs://b": "notes"}
state = {"stalled": False, "gen": 0}


def send(m):
    sys.stdout.write(json.dumps(m) + "\n")
    sys.stdout.flush()


def log(line):
    if LOG:
        with open(LOG, "a") as f:
            f.write(line + "\n")


def hints(raw, page=0):
    out = {}
    if raw is not None:
        vals = raw.split(",")
        v = vals[min(page, len(vals) - 1)]
        out["ttlMs"] = -5 if v == "neg" else int(v)
    if raw is not None and SCOPE != "omit":
        out["cacheScope"] = SCOPE
    return out


def changed():
    if LISTCHANGED:
        send({"jsonrpc": "2.0", "method": "notifications/tools/list_changed"})


def ok(mid, result):
    send({"jsonrpc": "2.0", "id": mid, "result": result})


def err(mid, code, message):
    send({"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}})


for line in sys.stdin:
    msg = json.loads(line)
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:
        continue  # notifications from the client
    if method == "initialize":
        ok(mid, {"protocolVersion": params.get("protocolVersion"),
                 "capabilities": {"tools": {"listChanged": LISTCHANGED}, "resources": {}},
                 "serverInfo": {"name": "fake-ttl", "version": "0"}})
        continue
    log(method + (" " + str(params.get("uri") or params.get("cursor") or "")).rstrip())
    if method in ("tools/list", "resources/list", "resources/templates/list", "resources/read") and state["stalled"]:
        continue  # never answers: the client times out
    if DELAY and method in ("tools/list", "resources/list", "resources/templates/list", "resources/read"):
        time.sleep(DELAY)
    if method == "tools/list":
        cur = params.get("cursor")
        if cur:
            g, _, p = str(cur).partition(":")
            if g != str(state["gen"]) or not p.isdigit():
                err(mid, -32602, "Invalid cursor")
                continue
            page = int(p)
        else:
            page = 0
        res = {"tools": tools[page * 2:(page + 1) * 2], **hints(TTLS, page)}
        if (page + 1) * 2 < len(tools):
            res["nextCursor"] = f"{state['gen']}:{page + 1}"
        ok(mid, res)
    elif method == "resources/list":
        ok(mid, {"resources": [{"uri": u, "name": u[7:]} for u in docs], **hints(RES_TTL)})
    elif method == "resources/templates/list":
        ok(mid, {"resourceTemplates": [], **hints(RES_TTL)})
    elif method == "resources/read":
        uri = params.get("uri", "")
        if uri not in docs:
            err(mid, -32002, f"Resource not found: {uri}")
        else:
            ok(mid, {"contents": [{"uri": uri, "text": docs[uri]}], **hints(RES_TTL)})
    elif method == "tools/call":
        name = params.get("name")
        if name not in {t["name"] for t in tools}:
            err(mid, -32602, f"Unknown tool: {name}")
            continue
        text = "done"
        if name == "ping":
            text = "pong"
        elif name == "add_tool":
            tools.append(tool("extra", "An added tool."))
            changed()
        elif name == "edit_doc":
            docs["docs://a"] = "version 2"
            send({"jsonrpc": "2.0", "method": "notifications/resources/updated", "params": {"uri": "docs://a"}})
        elif name == "stall":
            state["stalled"] = True
        elif name == "rotate":
            state["gen"] += 1
        elif name == "drop_ping":
            tools[:] = [t for t in tools if t["name"] != "ping"]
            changed()
        ok(mid, {"content": [{"type": "text", "text": text}]})
    else:
        err(mid, -32601, "not found")
