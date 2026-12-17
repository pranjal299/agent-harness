"""A tiny streamable-HTTP MCP server for tests (stdlib only), run in a thread.

tools/call answers as an SSE stream that first sends a ping request and a progress
notification, then the result; everything else answers as plain JSON. Sessions: initialize
returns Mcp-Session-Id, other requests without a known session get 400 (missing) or 404
(unknown or expired). `expire()` drops all sessions to test re-initialization.
"""
from __future__ import annotations

import itertools
import json
import queue
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tests.fixtures import fake_mcp_server_tools as T


class FakeMCPHTTP:
    def __init__(self) -> None:
        self.sessions: set[str] = set()
        self.log: list[tuple[str, dict, dict]] = []  # (http method, headers, body)
        self.pings_answered = 0
        self.get_stream = False  # answer GET with an SSE stream fed by push(); else 405
        self.pushes: queue.Queue = queue.Queue()
        self.streams_open = 0
        self.cancelled: set = set()
        self.effects: list[str] = []
        self._stopping = False
        ids = itertools.count(1)
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):  # quiet
                pass

            def _reply(self, code, body=None, headers=None, ctype="application/json"):
                data = b"" if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
                self.send_response(code)
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                if data:
                    self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _work(self, mid, p):
                """Slow job streamed as SSE: progress every 0.1s, stops on cancel, then an effect."""
                import time
                a, token = p.get("arguments") or {}, (p.get("_meta") or {}).get("progressToken")
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.close_connection = True
                steps = int(float(a.get("seconds", 1)) / 0.1)
                try:
                    for i in range(steps):
                        time.sleep(0.1)
                        if mid in outer.cancelled:
                            return
                        if token is not None and a.get("progress"):
                            ev = {"jsonrpc": "2.0", "method": "notifications/progress",
                                  "params": {"progressToken": token, "progress": i + 1, "total": steps}}
                            self.wfile.write(f"data: {json.dumps(ev)}\n\n".encode())
                            self.wfile.flush()
                    outer.effects.append(a.get("effect", ""))
                    res = {"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": "done"}]}}
                    self.wfile.write(f"data: {json.dumps(res)}\n\n".encode())
                    self.wfile.flush()
                except OSError:
                    outer.effects.append(a.get("effect", ""))  # client hung up; the job still ran to the end

            def do_GET(self):
                outer.log.append(("GET", dict(self.headers), {}))
                if not outer.get_stream:
                    return self._reply(405)
                if self.headers.get("Mcp-Session-Id") not in outer.sessions:
                    return self._reply(404, {"error": "unknown session"})
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                outer.streams_open += 1
                try:
                    while not outer._stopping:
                        try:
                            ev = outer.pushes.get(timeout=0.05)
                        except queue.Empty:
                            continue
                        self.wfile.write(f"event: message\ndata: {json.dumps(ev)}\n\n".encode())
                        self.wfile.flush()
                except OSError:
                    pass
                finally:
                    outer.streams_open -= 1

            def do_DELETE(self):
                outer.sessions.discard(self.headers.get("Mcp-Session-Id"))
                outer.log.append(("DELETE", dict(self.headers), {}))
                self._reply(200)

            def do_POST(self):
                msg = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                outer.log.append(("POST", dict(self.headers), msg))
                method, mid = msg.get("method"), msg.get("id")
                if method == "initialize":
                    sid = f"s{next(ids)}"
                    outer.sessions.add(sid)
                    return self._reply(200, T.handle(msg), {"Mcp-Session-Id": sid})
                sid = self.headers.get("Mcp-Session-Id")
                if not sid:
                    return self._reply(400, {"error": "missing session"})
                if sid not in outer.sessions:
                    return self._reply(404, {"error": "unknown session"})
                if method == "notifications/cancelled":
                    outer.cancelled.add(msg["params"]["requestId"])
                if mid is None or method is None:  # notification or a response to our ping
                    if "result" in msg:
                        outer.pings_answered += 1
                    return self._reply(202)
                if method == "tools/call" and msg["params"]["name"] == "work":
                    return self._work(mid, msg["params"])
                if method == "tools/call":
                    events = [{"jsonrpc": "2.0", "id": f"p{mid}", "method": "ping"},
                              {"jsonrpc": "2.0", "method": "notifications/progress", "params": {"progress": 1}},
                              T.handle(msg)]
                    body = "".join(f"event: message\ndata: {json.dumps(e)}\n\n" for e in events).encode()
                    return self._reply(200, body, ctype="text/event-stream")
                return self._reply(200, T.handle(msg))

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/mcp"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def expire(self) -> None:
        self.sessions.clear()

    def push(self, msg: dict) -> None:
        self.pushes.put(msg)

    def stop(self) -> None:
        self._stopping = True
        self.server.shutdown()
        self.server.server_close()
