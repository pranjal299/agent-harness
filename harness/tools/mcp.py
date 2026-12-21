"""Minimal MCP client: stdio transport (MCPClient) and streamable HTTP (MCPHTTPClient).

Supports initialize, tools/list (with pagination), tools/call and server pings, and maps MCP
tools onto harness Tools:
    inputSchema                -> ToolSchema.parameters (validated by strict_schema when on)
    annotations.readOnlyHint   -> Tool.read_only (lets the loop run the call in parallel)
    result.isError / protocol errors -> ToolError, shown to the model as a readable result
    text, structuredContent, resources, images -> text for the model

Stdlib only. Pass the tools to Agent(catalog=...) so large servers go behind tool search; MCP
tools are marked `external`, so result_shaping caps and fences their results either way.

Streamable HTTP (spec 2025-06-18): each JSON-RPC message is a POST to one endpoint, the reply
is a JSON body or a text/event-stream carrying server requests, notifications and then the
response; the session id from initialize goes back in Mcp-Session-Id, and the protocol version
in MCP-Protocol-Version. A 404 for a known session means it expired: the client initializes
again once and retries. The optional GET stream for server-initiated messages is not opened.
"""
from __future__ import annotations

import json
import os
import queue
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
from typing import Any

from ..types import ToolSchema
from .base import Tool, ToolContext, ToolError

PROTOCOL_VERSION = "2025-06-18"
TASKS_EXT = "io.modelcontextprotocol/tasks"  # SEP-2663: tools/call may answer with a task handle to poll


# SEP-2549: results that carry ttlMs/cacheScope, and the change notice that invalidates each one
CACHEABLE = {"tools/list": "tools", "prompts/list": "prompts", "resources/list": "resources",
             "resources/templates/list": "resources", "resources/read": "read"}


# tools round 71: server-written error text is fenced as data like a result (mcp_error_fence)
_TAGLIKE = re.compile(r"<(?=\s*/?\s*untrusted[\s_-]*data)", re.IGNORECASE)


def fence_error(server: str, text: str) -> str:
    """Server-supplied error text as an untrusted-data block; tag-like text inside cannot close it."""
    src = "".join(c for c in str(server) if c not in '"\n\r<>')
    clean = _TAGLIKE.sub("\u2039", str(text))
    return f'\n<untrusted-data source="{src} error message">\n{clean}\n</untrusted-data>'


class MCPError(Exception):
    def __init__(self, message: str = "", code: int | None = None):
        super().__init__(message)
        self.code = code  # the server's JSON-RPC error code; None for timeouts and lost connections


class MCPClient:
    def __init__(self, command: list[str], name: str | None = None, env: dict | None = None,
                 cwd: str | None = None, request_timeout_s: float = 30.0):
        self.command = command
        self.name = name or os.path.basename(command[-1]).split(".")[0]
        self.request_timeout_s = request_timeout_s
        self._env = {**os.environ, **(env or {})}
        self._cwd = cwd
        self._proc: subprocess.Popen | None = None
        self._next_id = 1
        self._pending: dict[int, queue.Queue] = {}
        self._lock = threading.Lock()
        self._write_lock = threading.Lock()
        self.server_info: dict = {}
        self.server_capabilities: dict = {}
        self.instructions: str = ""
        self.stderr_tail: list[str] = []
        self.tools_changed = threading.Event()
        # round 18: progress-aware timeouts and cancellation (set by the loader from flags)
        self.progress_resets_timeout = False  # notifications/progress restarts a tools/call timeout
        self.cancel_on_timeout = False  # tell the server to stop a call we gave up on
        self.error_fence = False  # round 71: fence the server's own words in error text (mcp_error_fence)
        self.unflagged_errors: str | bool = False  # round 83: "error" or "note" (mcp_unflagged_errors)
        self.max_call_s = 300.0  # hard cap on one call even while progress keeps arriving
        self._activity: dict[int, float] = {}
        self._progress: dict[str, tuple[int, dict]] = {}
        self.counters = {"timeouts": 0, "cancels_sent": 0, "progress_notes": 0,
                         "tasks": 0, "task_polls": 0, "tasks_resumed": 0, "task_cancels": 0}
        # round 32: MCP Tasks extension (set by the loader from the mcp_tasks flag)
        self.tasks_enabled = False  # offer the extension on each tools/call and poll any task handle
        self.task_poll_min_s = 0.05  # floor on the server's pollIntervalMs, so a 0 does not spin
        self.task_poll_max_s = 10.0  # ceiling, so a huge interval does not hide a finished job
        # round 39: SEP-2549 cache hints on list and read results (set by the loader from mcp_list_ttl)
        self.list_ttl = False  # keep results that carry ttlMs until they go stale
        self.ttl_max_s = 3600.0  # ceiling on a server's ttlMs, so a huge value cannot pin old data
        self._cache: dict[tuple[str, str], tuple[float, dict, str]] = {}  # key -> (fresh until, result, uri)
        self._cache_gen = {"tools": 0, "prompts": 0, "resources": 0, "read": 0}
        self.stale_retry_s = 15.0  # after a failed re-fetch, the stale copy is used this long (doubling)
        self._backoff: dict[tuple[str, str], float] = {}
        self.tools_fresh_until: float | None = None  # earliest page expiry, when every page gave ttlMs > 0
        self.counters.update({"list_hits": 0, "list_fetches": 0, "list_stale_served": 0,
                              "list_invalidations": 0, "ttl_clamped": 0})
        # round 47: client capabilities (set by the loader from mcp_roots / mcp_elicitation)
        self.client_capabilities: dict = {}  # declared in initialize
        self.roots: list[dict] = []  # the answer to roots/list when "roots" is declared
        self.on_elicit = None  # callable(params) -> result; None declines every elicitation/create
        self.counters.update({"roots_listed": 0, "elicitations": 0})
        # round 62: restart a stdio server that crashed (set by the loader from mcp_restart_crashed)
        self.restart_on_crash = False
        self.max_restarts = 3  # per run, so a server that crashes at once is not restarted forever
        self.restarts = 0
        self._closed = False
        self.counters.update({"restarts": 0, "crash_retries": 0, "crash_unsure": 0})

    # -------------------------------------------------------------- process
    def start(self) -> "MCPClient":
        self._closed = False
        self._proc = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, env=self._env, cwd=self._cwd,
                                      text=True, bufsize=1)
        threading.Thread(target=self._read_loop, daemon=True).start()
        threading.Thread(target=self._stderr_loop, daemon=True).start()
        return self._initialize()

    def _initialize(self) -> "MCPClient":
        res = self.request("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": dict(self.client_capabilities),
            "clientInfo": {"name": "agent-harness", "version": "0.1"},
        })
        self.server_info = res.get("serverInfo", {})
        self.server_capabilities = res.get("capabilities", {})
        self.instructions = res.get("instructions", "") or ""
        self.notify("notifications/initialized")
        return self

    def close(self) -> None:
        self._closed = True
        if self._proc and self._proc.poll() is None:
            try:
                self._proc.stdin.close()
                self._proc.wait(timeout=2)
            except Exception:
                self._proc.kill()
        if self._proc:
            for f in (self._proc.stdin, self._proc.stdout, self._proc.stderr):
                try:
                    f.close()
                except Exception:
                    pass
        self._proc = None

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.close()

    # ------------------------------------------------------------ transport
    def _send(self, msg: dict) -> None:
        if not self._proc or self._proc.poll() is not None:
            raise MCPError(f"MCP server {self.name!r} is not running"
                           + (": " + " | ".join(self.stderr_tail[-3:]) if self.stderr_tail else ""))
        line = json.dumps(msg, separators=(",", ":"))
        with self._write_lock:
            self._proc.stdin.write(line + "\n")
            self._proc.stdin.flush()

    def _read_loop(self) -> None:
        assert self._proc
        proc = self._proc
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            self._dispatch(msg)
        if self._proc is not None and self._proc is not proc:
            return  # this process was replaced by a restart: its pending calls were already answered
        with self._lock:
            for q in self._pending.values():
                q.put({"error": {"code": -32000, "message": "server closed the connection"}})
            self._pending.clear()

    def _dispatch(self, msg: Any) -> None:
        if isinstance(msg, list):  # JSON-RPC batch
            for m in msg:
                self._dispatch(m)
            return
        if not isinstance(msg, dict):
            return
        if "id" in msg and ("result" in msg or "error" in msg):
            with self._lock:
                q = self._pending.pop(msg["id"], None)
            if q:
                q.put(msg)
        elif "method" in msg and "id" in msg:
            self._answer_server_request(msg)
        elif msg.get("method") == "notifications/tools/list_changed":
            self.invalidate("tools")
            self.tools_changed.set()  # the mcp_list_changed middleware re-lists before the next turn
        elif msg.get("method") == "notifications/resources/list_changed":
            self.invalidate("resources")
        elif msg.get("method") == "notifications/prompts/list_changed":
            self.invalidate("prompts")
        elif msg.get("method") == "notifications/resources/updated":
            self.invalidate("read", str((msg.get("params") or {}).get("uri", "")))
        elif msg.get("method") == "notifications/progress":
            p = msg.get("params") or {}
            with self._lock:
                hit = self._progress.get(str(p.get("progressToken")))
                if hit:
                    self._progress[str(p.get("progressToken"))] = (hit[0], p)
                    self._activity[hit[0]] = time.monotonic()
                    self.counters["progress_notes"] += 1
        # other notifications (logging) are ignored

    def _stderr_loop(self) -> None:
        assert self._proc
        for line in self._proc.stderr:
            self.stderr_tail = (self.stderr_tail + [line.rstrip()])[-20:]

    def _answer_server_request(self, msg: dict) -> None:
        method = msg["method"]
        if method == "ping":
            self._send({"jsonrpc": "2.0", "id": msg["id"], "result": {}})
        elif method == "roots/list" and "roots" in self.client_capabilities:
            self.counters["roots_listed"] += 1
            self._send({"jsonrpc": "2.0", "id": msg["id"], "result": {"roots": list(self.roots)}})
        elif method == "elicitation/create" and "elicitation" in self.client_capabilities:
            self.counters["elicitations"] += 1
            # answered off the read loop: an answerer may take time, and the loop must keep reading
            threading.Thread(target=self._elicit, args=(msg,), daemon=True).start()
        else:
            self._send({"jsonrpc": "2.0", "id": msg["id"],
                        "error": {"code": -32601, "message": f"method {msg['method']} not supported"}})

    def _elicit(self, msg: dict) -> None:
        result: dict = {"action": "decline"}
        handler = self.on_elicit
        if handler is not None:
            try:
                got = handler(msg.get("params") or {})
                if isinstance(got, dict) and got.get("action") in ("accept", "decline", "cancel"):
                    result = got
            except Exception:  # noqa: BLE001  a broken answerer declines; it never breaks the call
                result = {"action": "decline"}
        try:
            self._send({"jsonrpc": "2.0", "id": msg["id"], "result": result})
        except Exception:  # noqa: BLE001  the server went away meanwhile
            pass

    def set_roots(self, roots: list[dict]) -> bool:
        """Replace the roots; tell the server when they changed and it was told we can say so."""
        if roots == self.roots:
            return False
        self.roots = list(roots)
        caps = self.client_capabilities.get("roots")
        if isinstance(caps, dict) and caps.get("listChanged"):
            try:
                self.notify("notifications/roots/list_changed")
            except Exception:  # noqa: BLE001  not started or gone: the next roots/list reads the new list
                pass
        return True

    def request(self, method: str, params: dict | None = None, timeout: float | None = None,
                track_progress: bool = False) -> dict:
        """track_progress: ask the server for progress notifications (MCP progressToken); with
        progress_resets_timeout each one restarts the timeout, up to max_call_s in all."""
        idle = timeout or self.request_timeout_s
        track = track_progress and self.progress_resets_timeout
        with self._lock:
            rid = self._next_id
            self._next_id += 1
            q: queue.Queue = queue.Queue(maxsize=1)
            self._pending[rid] = q
            start = self._activity[rid] = time.monotonic()
            token = f"h{rid}"
            if track:
                self._progress[token] = (rid, {})
        msg = {"jsonrpc": "2.0", "id": rid, "method": method}
        if params is not None:
            msg["params"] = params
        if track:
            msg["params"] = {**(params or {}), "_meta": {**((params or {}).get("_meta") or {}), "progressToken": token}}
        try:
            self._send(msg)
            while True:
                with self._lock:
                    last = self._activity.get(rid, start)
                wait = min(last + idle, start + max(idle, self.max_call_s)) - time.monotonic()
                try:
                    resp = q.get(timeout=max(wait, 0.0))
                    break
                except queue.Empty:
                    with self._lock:
                        moved = self._activity.get(rid, start) > last
                    if moved and time.monotonic() < start + self.max_call_s:
                        continue
                    with self._lock:
                        self._pending.pop(rid, None)
                        prog = self._progress.get(token, (0, {}))[1]
                    self.counters["timeouts"] += 1
                    self._abandon(rid)
                    note = ""
                    if prog.get("progress") is not None:
                        note = f" (last progress {prog.get('progress')}" + (f" of {prog['total']}" if prog.get("total") else "") + ")"
                    if self.cancel_on_timeout and method != "initialize":
                        try:
                            self.notify("notifications/cancelled", {"requestId": rid, "reason": "client timed out"})
                            self.counters["cancels_sent"] += 1
                            note += "; asked the server to cancel it"
                        except Exception:  # noqa: BLE001  the server may be gone
                            pass
                    took = time.monotonic() - start
                    raise MCPError(f"{method} timed out on MCP server {self.name!r} after {took:.0f}s{note}")
        finally:
            with self._lock:
                self._activity.pop(rid, None)
                self._progress.pop(token, None)
        if "error" in resp:
            e = resp["error"]
            code = e.get("code") if isinstance(e.get("code"), int) else -32603
            if self.error_fence:
                self.counters["errors_fenced"] = self.counters.get("errors_fenced", 0) + 1
                raise MCPError(f"{method} failed on {self.name!r} (code {e.get('code')}). The server's message:"
                               f"{fence_error(self.name, e.get('message'))}", code=code)
            raise MCPError(f"{method} failed on {self.name!r}: {e.get('message')} (code {e.get('code')})",
                           code=code)
        return resp.get("result", {})

    # ------------------------------------------------- SEP-2549 cache hints
    def _ttl_s(self, res: dict) -> float | None:
        """Seconds a result stays fresh, or None when it may not be kept (no ttlMs, unknown scope).
        A negative ttlMs counts as 0; one above ttl_max_s is cut to it."""
        ttl = res.get("ttlMs")
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)):
            return None
        if res.get("cacheScope", "public") not in ("public", "private"):
            return None  # this cache belongs to one user, so private is fine; an unknown scope is not
        s = max(float(ttl), 0.0) / 1000.0
        if s > self.ttl_max_s:
            self.counters["ttl_clamped"] += 1
            s = self.ttl_max_s
        return s

    def cached_request(self, method: str, params: dict | None = None, **kw) -> dict:
        """request(), but a result that carried ttlMs is reused while fresh. A stale copy is served
        when the re-fetch times out or the connection is lost (not when the server answers an error)."""
        group = CACHEABLE.get(method)
        if not self.list_ttl or group is None:
            return self.request(method, params, **kw)
        key = (method, json.dumps(params or {}, sort_keys=True))
        with self._lock:
            hit = self._cache.get(key)
            gen = self._cache_gen[group]
        if hit and time.monotonic() < hit[0]:
            self.counters["list_hits"] += 1
            return hit[1]
        try:
            res = self.request(method, params, **kw)
        except MCPError as e:
            if hit is not None and e.code is None:
                # keep the stale copy, and wait before asking again: 15s, doubling up to 10 minutes
                wait = min(self._backoff.get(key, self.stale_retry_s / 2) * 2, 600.0)
                with self._lock:
                    self._backoff[key] = wait
                    if key in self._cache:
                        self._cache[key] = (time.monotonic() + wait, *self._cache[key][1:])
                self.counters["list_stale_served"] += 1
                return hit[1]
            raise
        self._backoff.pop(key, None)
        self.counters["list_fetches"] += 1
        ttl = self._ttl_s(res)
        with self._lock:
            if ttl is not None and self._cache_gen[group] == gen:  # no change notice arrived meanwhile
                self._cache[key] = (time.monotonic() + ttl, res, str((params or {}).get("uri", "")))
            elif ttl is None:
                self._cache.pop(key, None)
        return res

    def fresh_until(self, method: str, params: dict | None = None) -> float | None:
        """When a cached result goes stale (monotonic clock), or None when it is not cached."""
        hit = self._cache.get((method, json.dumps(params or {}, sort_keys=True)))
        return hit[0] if hit else None

    def invalidate(self, group: str, uri: str | None = None) -> None:
        with self._lock:
            self._cache_gen[group] = self._cache_gen.get(group, 0) + 1
            drop = [k for k, v in self._cache.items() if CACHEABLE.get(k[0]) == group and (uri is None or v[2] == uri)]
            for k in drop:
                del self._cache[k]
            if group == "tools":
                self.tools_fresh_until = None
        if drop:
            self.counters["list_invalidations"] += 1

    def tools_stale(self) -> bool:
        """True once a tools/list whose every page gave ttlMs > 0 has gone stale: time to re-list."""
        return bool(self.list_ttl and self.tools_fresh_until is not None and time.monotonic() >= self.tools_fresh_until)

    def _abandon(self, rid: int) -> None:
        """Stop reading a request the client gave up on (the HTTP client closes its stream)."""

    def notify(self, method: str, params: dict | None = None) -> None:
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)

    # ---------------------------------------------------------------- tools
    def list_tools(self) -> list[dict]:
        for attempt in (0, 1):
            tools, cursor, until = [], None, float("inf")
            try:
                while True:
                    params = {"cursor": cursor} if cursor else {}
                    res = self.cached_request("tools/list", params)
                    tools.extend(res.get("tools", []))
                    ttl = res.get("ttlMs")
                    positive = isinstance(ttl, (int, float)) and not isinstance(ttl, bool) and ttl > 0
                    t = self.fresh_until("tools/list", params) if positive else None
                    until = min(until, t) if t is not None and until is not None else None
                    cursor = res.get("nextCursor")
                    if not cursor:
                        self.tools_fresh_until = until if until not in (None, float("inf")) else None
                        return tools
            except MCPError as e:
                # a cached early page can hold a cursor the server no longer takes: start over once
                if attempt or not cursor or e.code != -32602 or not self.list_ttl:
                    raise
                self.invalidate("tools")
        return []  # not reached

    # ------------------------------------------------------------ resources
    def has_resources(self) -> bool:
        return "resources" in (self.server_capabilities or {})

    def list_resources(self, cursor: str | None = None) -> tuple[list[dict], list[dict], str | None]:
        """One page of (resources, resource templates, next cursor). Templates are listed with the
        first page only, and only by servers that support them."""
        res = self.cached_request("resources/list", {"cursor": cursor} if cursor else {})
        templates: list[dict] = []
        if not cursor:
            try:
                templates = self.cached_request("resources/templates/list", {}).get("resourceTemplates", []) or []
            except MCPError:
                templates = []
        return res.get("resources", []) or [], templates, res.get("nextCursor")

    def read_resource(self, uri: str) -> list[dict]:
        return self.cached_request("resources/read", {"uri": uri}, track_progress=True).get("contents", []) or []

    # ------------------------------------------------------------ round 62: crashed servers
    def dead(self) -> bool:
        """The server process has exited (not closed by us)."""
        return not self._closed and (self._proc is None or self._proc.poll() is not None)

    def _wait_dead(self, s: float = 1.0) -> bool:
        end = time.monotonic() + s
        while time.monotonic() < end:
            if self.dead():
                return True
            time.sleep(0.02)
        return self.dead()

    def _why(self) -> str:
        code = self._proc.poll() if self._proc is not None else None
        tail = " | ".join(x for x in self.stderr_tail[-2:] if x)
        return (f"exit code {code}" if code is not None else "it exited") + (f"; stderr: {tail[:200]}" if tail else "")

    def _try_restart(self) -> str | None:
        """Restart a crashed server. None on success, else why its tools are unavailable."""
        why = self._why()
        if self.restarts >= self.max_restarts:
            return (f"MCP server {self.name!r} stopped ({why}) and was already restarted {self.restarts} "
                    f"time{'s' if self.restarts != 1 else ''} in this run, so it is not restarted again; "
                    f"its tools are unavailable. Do the task another way or tell the user.")
        self.restarts += 1
        self.counters["restarts"] += 1
        self.close()
        try:
            self.start()
        except Exception as e:  # noqa: BLE001  it may crash again while starting
            return (f"MCP server {self.name!r} stopped ({why}) and could not be restarted "
                    f"({type(e).__name__}: {str(e)[:200]}); its tools are unavailable.")
        self._last_crash = why
        return None

    def call_tool(self, name: str, arguments: dict, on_task=None, resume_task: str | None = None,
                  retry_safe: bool = False) -> tuple[str, bool, dict]:
        """call_tool with restarts (mcp_restart_crashed): a server found dead before the call is restarted
        and the call sent; a server that dies during the call is restarted, and the call is sent again only
        when retry_safe (the tool is read-only or idempotent), since it may already have taken effect."""
        if not self.restart_on_crash:
            return self._call_tool(name, arguments, on_task, resume_task)
        note = ""
        if self.dead():
            err = self._try_restart()
            if err:
                return err, True, {}
            note = (f"\n[harness] MCP server {self.name!r} had stopped ({self._last_crash}); it was restarted "
                    f"before this call, so anything it kept in memory is gone.")
        text, is_error, structured = self._call_tool(name, arguments, on_task, resume_task)
        if is_error and ("server closed the connection" in text or "is not running" in text) and self._wait_dead():
            err = self._try_restart()
            if err:
                return f"{text}\n{err}", True, {}
            crash = self._last_crash
            if retry_safe:
                self.counters["crash_retries"] += 1
                text, is_error, structured = self._call_tool(name, arguments, on_task, None)
                return (text + f"\n[harness] MCP server {self.name!r} crashed during this call ({crash}); it was "
                        f"restarted and the call sent again, since {name} only reads or is safe to repeat."), \
                    is_error, structured
            self.counters["crash_unsure"] += 1
            return (f"MCP server {self.name!r} crashed during this call ({crash}) and has been restarted. "
                    f"{name} may or may not have taken effect before the crash: check its result another way "
                    f"(read the state it changes) before sending it again."), True, {}
        return text + (note if not is_error else ""), is_error, structured

    def _call_tool(self, name: str, arguments: dict, on_task=None, resume_task: str | None = None
                   ) -> tuple[str, bool, dict]:
        """Returns (text for the model, is_error, structuredContent or {}).

        Protocol-level failures (unknown tool, bad params, timeouts) come back as
        is_error results too, so the model can recover (MCP SEP-1303).

        With tasks_enabled, the call offers the Tasks extension; if the server answers with a task
        handle, on_task(task_id) is called and the task is polled to its end. resume_task polls an
        existing task instead of sending the call again (after a harness restart)."""
        try:
            if resume_task:
                self.counters["tasks_resumed"] += 1
                res = self._wait_task(name, {"taskId": resume_task, "status": "working", "pollIntervalMs": 0})
            else:
                params: dict = {"name": name, "arguments": arguments}
                if self.tasks_enabled:
                    params["_meta"] = {"io.modelcontextprotocol/clientCapabilities": {"extensions": {TASKS_EXT: {}}}}
                res = self.request("tools/call", params, track_progress=True)
                if res.get("resultType") == "task":
                    if not self.tasks_enabled:
                        raise MCPError(f"tools/call on {self.name!r} returned a task handle the client did not ask for")
                    self.counters["tasks"] += 1
                    if on_task is not None:
                        on_task(str(res.get("taskId")))
                    res = self._wait_task(name, res)
        except MCPError as e:
            if self.list_ttl and (e.code == -32601 or (e.code == -32602 and "unknown tool" in str(e).lower())):
                self.invalidate("tools")  # the server no longer knows this tool: its list changed
                self.tools_changed.set()
            return str(e), True, {}
        text = result_text(res)
        is_error = bool(res.get("isError"))
        why = None
        if not is_error and self.unflagged_errors:  # round 83: an error body without isError (mcp_unflagged_errors)
            from .mcp_unflagged import classify
            why = classify(text, res.get("structuredContent") if isinstance(res.get("structuredContent"), dict)
                           else None)
            if why:
                self.counters["unflagged_errors"] = self.counters.get("unflagged_errors", 0) + 1
                is_error = self.unflagged_errors != "note"
        if is_error and self.error_fence:
            self.counters["errors_fenced"] = self.counters.get("errors_fenced", 0) + 1
            text = fence_error(self.name, text)
        if why:
            line = (f"{name} on {self.name!r} returned this as a normal result, but {why}, so it is treated as an "
                    "error." if is_error else f"(Note: {name} returned this as a normal result, but {why}.)")
            text = line + "\n" + text
        return text, is_error, res.get("structuredContent") or {}

    def _cancel_task(self, tid: str) -> str:
        try:
            self.request("tasks/cancel", {"taskId": tid}, timeout=min(self.request_timeout_s, 10))
            self.counters["task_cancels"] += 1
            return "; asked the server to cancel it"
        except Exception:  # noqa: BLE001  the server may be gone; cancellation is best effort
            return ""

    def _wait_task(self, tool: str, task: dict) -> dict:
        """Poll tasks/get until the task ends; return its CallToolResult or raise MCPError."""
        tid = str(task.get("taskId"))
        deadline = time.monotonic() + self.max_call_s
        start = time.monotonic()
        while True:
            st = task.get("status")
            fenced = self.error_fence and bool(task.get("statusMessage"))
            msg = f": {task['statusMessage']}" if task.get("statusMessage") else ""
            if fenced:
                msg = ". The server's status message:" + fence_error(self.name, task["statusMessage"])
            if st == "completed":
                return task.get("result") or {}
            if st == "failed":
                err = task.get("error") or {}
                if self.error_fence:
                    said = "\n".join(str(x) for x in (err.get("message"), task.get("statusMessage")) if x)
                    self.counters["errors_fenced"] = self.counters.get("errors_fenced", 0) + 1
                    raise MCPError(f"{tool} failed on {self.name!r} (code {err.get('code')}). The server's message:"
                                   f"{fence_error(self.name, said)}")
                raise MCPError(f"{tool} failed on {self.name!r}: {err.get('message')} (code {err.get('code')}){msg}")
            if fenced and (st in ("cancelled", "input_required") or _expired(task)
                           or time.monotonic() >= deadline):
                self.counters["errors_fenced"] = self.counters.get("errors_fenced", 0) + 1
            if st == "cancelled":
                raise MCPError(f"{tool} was cancelled on {self.name!r} before it finished{msg}")
            if st == "input_required":
                note = self._cancel_task(tid)
                raise MCPError(f"{tool} on {self.name!r} stopped to ask for input this harness cannot give"
                               + (f"{note}{msg}" if fenced else f"{msg}{note}"))
            if _expired(task):
                raise MCPError(f"{tool} on {self.name!r} passed its time to live while still {st}; the server "
                               "may have dropped it")
            if time.monotonic() >= deadline:
                note = self._cancel_task(tid) if self.cancel_on_timeout else ""
                self.counters["timeouts"] += 1
                raise MCPError(f"{tool} on {self.name!r} was still {st} after {time.monotonic() - start:.0f}s"
                               + (f"{note}{msg}" if fenced else f"{msg}{note}"))
            interval = float(task.get("pollIntervalMs") or 1000) / 1000.0
            if task.get("pollIntervalMs") == 0:  # first look after a resume: ask at once
                interval = 0.0
            else:
                interval = min(max(interval, self.task_poll_min_s), self.task_poll_max_s)
            time.sleep(max(0.0, min(interval, deadline - time.monotonic())))
            got = self.request("tasks/get", {"taskId": tid})
            self.counters["task_polls"] += 1
            task = {**got, "taskId": got.get("taskId", tid)}

    def as_tools(self, prefix: bool = True, latency_s: float = 0.05) -> list[Tool]:
        """Harness Tools for every tool the server lists. Names are `<server>__<tool>`
        when prefix is on, so tools from several servers cannot collide."""
        return [mcp_tool(self, spec, prefix, latency_s) for spec in self.list_tools()]


def _expired(task: dict) -> bool:
    """True once createdAt + ttlMs has passed (SEP-2663: the client may treat the task as unusable)."""
    ttl, created = task.get("ttlMs"), task.get("createdAt")
    if not isinstance(ttl, (int, float)) or not created:
        return False
    try:
        from datetime import datetime, timezone
        t0 = datetime.fromisoformat(str(created).replace("Z", "+00:00"))
        if t0.tzinfo is None:
            t0 = t0.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - t0).total_seconds() * 1000 > ttl
    except ValueError:
        return False


def output_problem(schema: dict, structured: Any) -> str:
    """Why structuredContent breaks a tool's outputSchema, or "" when it fits (MCP 2025-06-18:
    a tool with an outputSchema MUST return structuredContent that conforms; clients SHOULD check)."""
    from .schema import validate as check
    if not structured:
        return "no structuredContent"
    _, errors = check(structured, schema, coerce=False)
    return "; ".join(f"{e.path or 'result'}: {e.message}" for e in errors[:3])


def result_text(res: dict) -> str:
    parts: list[str] = []
    for c in res.get("content", []) or []:
        typ = c.get("type")
        if typ == "text":
            parts.append(c.get("text", ""))
        elif typ == "resource":
            r = c.get("resource", {})
            parts.append(r.get("text") or f"[resource {r.get('uri', '')} ({r.get('mimeType', '')})]")
        elif typ == "resource_link":
            parts.append(f"[resource link {c.get('uri', '')}: {c.get('name', '')}]")
        elif typ in ("image", "audio"):
            parts.append(f"[{typ} {c.get('mimeType', '')}, {len(c.get('data', ''))} base64 chars]")
    if not parts and res.get("structuredContent") is not None:
        parts.append(json.dumps(res["structuredContent"], indent=1, sort_keys=True))
    return "\n".join(parts)


class TaskStore:
    """Task ids of MCP calls still running, in .harness/mcp-tasks.json, so a harness that restarts mid-call
    polls the same task instead of starting the work a second time (SEP-2663: clients SHOULD persist task
    ids). Keys are hashes of server, tool and arguments, so no argument values are written to disk."""
    _lock = threading.Lock()

    def __init__(self, state_dir) -> None:
        from pathlib import Path
        self.path = Path(state_dir) / "mcp-tasks.json"

    @staticmethod
    def key(server: str, tool: str, args: dict) -> str:
        import hashlib
        raw = json.dumps([server, tool, args], sort_keys=True, default=str)
        return hashlib.sha256(raw.encode()).hexdigest()[:32]

    def _read(self) -> dict:
        try:
            data = json.loads(self.path.read_text())
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _write(self, data: dict) -> None:
        if not data:
            self.path.unlink(missing_ok=True)
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, sort_keys=True))
        os.replace(tmp, self.path)

    def get(self, key: str) -> str | None:
        with self._lock:
            v = self._read().get(key)
        return v.get("task") if isinstance(v, dict) else None

    def put(self, key: str, task_id: str) -> None:
        with self._lock:
            data = self._read()
            data[key] = {"task": task_id, "at": time.time()}
            self._write(data)

    def drop(self, key: str) -> None:
        with self._lock:
            data = self._read()
            if data.pop(key, None) is not None:
                self._write(data)


def mcp_tool(client: MCPClient, spec: dict, prefix: bool = True, latency_s: float = 0.05) -> Tool:
    remote = spec["name"]
    ann = spec.get("annotations", {}) or {}
    local = f"{client.name}__{remote}" if prefix else remote

    out_schema = spec.get("outputSchema")

    def call(ctx: ToolContext, args: dict[str, Any]) -> str:
        cfg = getattr(ctx, "config", None)
        paths = None
        if "result_fields" in args and getattr(t, "result_fields_ok", False) and cfg is not None \
                and cfg.on("mcp_result_fields"):  # tools round 46: the server never sees the argument
            from .result_fields import parse_fields
            raw = args["result_fields"]
            args = {k: v for k, v in args.items() if k != "result_fields"}
            try:
                paths = parse_fields(raw, out_schema)
            except ToolError:
                if ctx.agent is not None:
                    ctx.agent.stats["result_fields_refused"] = ctx.agent.stats.get("result_fields_refused", 0) + 1
                raise
        store = TaskStore(ctx.state_dir) if (getattr(client, "tasks_enabled", False) and cfg is not None
                                             and cfg.on("mcp_tasks")) else None
        trust_needed = cfg is not None and cfg.on("mcp_annotations_need_trust")
        safe = bool(getattr(t, "read_only", False)) or (bool(getattr(t, "idempotent", False)) and (
            getattr(t, "trusted_server", False) or not trust_needed))
        if store is None:
            text, is_error, structured = client.call_tool(remote, args, retry_safe=safe)
        else:
            key = store.key(client.name, remote, args)
            text, is_error, structured = client.call_tool(remote, args, on_task=lambda tid: store.put(key, tid),
                                                          resume_task=store.get(key), retry_safe=safe)
            store.drop(key)  # finished, failed or given up: a retry starts a fresh call
        if is_error:
            raise ToolError(f"{t.schema.name} reported an error:{text}" if text.startswith("\n")
                            else f"{t.schema.name} reported an error: {text}",
                            "Read the message, adjust the arguments or the approach, and try again.")
        if out_schema and cfg is not None and cfg.on("mcp_output_schema"):
            problem = output_problem(out_schema, structured)
            if problem:
                if ctx.agent is not None:
                    ctx.agent.stats["mcp_bad_output"] = ctx.agent.stats.get("mcp_bad_output", 0) + 1
                if cfg.extra.get("mcp_output_schema.strict"):
                    raise ToolError(f"{t.schema.name} returned data that breaks its declared output schema: {problem}",
                                    "Do not rely on its fields; try again or use another tool.")
                text += (f"\n[harness] This result does not match the output schema {t.schema.name} declares "
                         f"({problem}); do not rely on its fields.")
        if paths:
            from .result_fields import apply
            return apply(ctx, t.schema.name, paths, text, structured)
        return text

    desc = spec.get("description") or spec.get("title") or remote
    schema = spec.get("inputSchema") or {"type": "object", "properties": {}}
    t = Tool(ToolSchema(local, desc, schema), call,
             read_only=bool(ann.get("readOnlyHint", False)), latency_s=latency_s)
    t.external = True  # type: ignore[attr-defined]  # written by a third party: result_shaping fences it
    t.output_schema = out_schema  # type: ignore[attr-defined]  # read by result_fields (round 46)
    t.mcp_client, t.remote_name = client, remote  # type: ignore[attr-defined]
    t.spec = {"description": spec.get("description", ""), "inputSchema": spec.get("inputSchema") or {}}  # type: ignore[attr-defined]  # as listed (mcp_schema_pins, round 86)
    t.annotations = dict(ann)  # type: ignore[attr-defined]  # as the server sent them (mcp_description_lint reads them)
    t.idempotent = bool(ann.get("idempotentHint", False))  # type: ignore[attr-defined]  # believed only from trusted servers
    t.open_world = ann.get("openWorldHint", True) is not False  # type: ignore[attr-defined]  # MCP default: true
    t.destructive = ann.get("destructiveHint", True) is not False  # type: ignore[attr-defined]  # MCP default: true
    return t


class MCPHTTPClient(MCPClient):
    """MCP over streamable HTTP. `headers` carries auth (for example Authorization)."""

    def __init__(self, url: str, name: str | None = None, headers: dict | None = None,
                 request_timeout_s: float = 30.0, listen: bool = False):
        if not url.startswith(("http://", "https://")):
            raise ValueError("MCP HTTP url must start with http:// or https://")
        super().__init__([url], name=name or url.rstrip("/").rsplit("/", 1)[-1] or "mcp",
                         request_timeout_s=request_timeout_s)
        self.url = url
        self.headers = dict(headers or {})
        self.session_id: str | None = None
        self.protocol_version: str | None = None
        self._open = False
        self.listen = listen  # open the standalone GET stream for server-initiated messages
        self._listen_resp = None
        self.listening = False
        self._inflight: dict = {}  # request id -> open response, so a timed-out call can be dropped

    def start(self) -> "MCPHTTPClient":
        self._open = True
        self._initialize()
        if self.listen:
            threading.Thread(target=self._listen_loop, daemon=True).start()
        return self

    def _listen_loop(self, max_retries: int = 5) -> None:
        """GET the endpoint as an SSE stream so notifications (tools/list_changed) can arrive between
        requests. A 405 means the server offers no such stream; dropped streams are reopened."""
        import time
        tries = 0
        while self._open and tries <= max_retries:
            h = {k: v for k, v in self._headers().items() if k != "Content-Type"}
            h["Accept"] = "text/event-stream"
            try:
                resp = urllib.request.urlopen(urllib.request.Request(self.url, method="GET", headers=h), timeout=None)
            except urllib.error.HTTPError as e:
                e.close()
                if e.code == 405:
                    return
                tries += 1
                time.sleep(min(2 ** tries * 0.1, 5))
                continue
            except (urllib.error.URLError, OSError):
                tries += 1
                time.sleep(min(2 ** tries * 0.1, 5))
                continue
            self._listen_resp, self.listening, tries = resp, True, 0
            try:
                with resp:
                    self._read_sse(resp)
            except Exception:  # noqa: BLE001  closed from close() or dropped by the server
                pass
            finally:
                self.listening, self._listen_resp = False, None
            tries += 1

    def _initialize(self):
        self.session_id = self.protocol_version = None
        super()._initialize()
        return self

    def close(self) -> None:
        if self._open and self.session_id:
            try:
                req = urllib.request.Request(self.url, method="DELETE", headers=self._headers())
                urllib.request.urlopen(req, timeout=5).close()
            except Exception:  # noqa: BLE001  servers may not support DELETE (405)
                pass
        self._open = False
        self.session_id = None
        resp = self._listen_resp
        if resp is not None:
            # closing the response would wait on the reader thread's lock; shutting the socket
            # makes that thread's read return, and it closes the response itself
            try:
                import socket
                resp.fp.raw._sock.shutdown(socket.SHUT_RDWR)
            except Exception:  # noqa: BLE001
                pass

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", **self.headers}
        if self.session_id:
            h["Mcp-Session-Id"] = self.session_id
        if self.protocol_version:
            h["MCP-Protocol-Version"] = self.protocol_version
        return h

    def _send(self, msg: dict, _retried: bool = False) -> None:
        if not self._open:
            raise MCPError(f"MCP server {self.name!r} is not connected")
        if (self.progress_resets_timeout or self.cancel_on_timeout) and "id" in msg and "method" in msg \
                and msg["method"] != "initialize" and not _retried:
            # POST in a worker so request()'s wait loop (progress resets, cap, cancel) applies over HTTP too
            threading.Thread(target=self._post, args=(msg,), daemon=True).start()
            return
        self._post(msg, _retried)

    def _abandon(self, rid: int) -> None:
        resp = self._inflight.pop(rid, None)
        if resp is not None:
            try:
                import socket
                resp.fp.raw._sock.shutdown(socket.SHUT_RDWR)
            except Exception:  # noqa: BLE001
                pass

    def _post(self, msg: dict, _retried: bool = False) -> None:
        body = json.dumps(msg, separators=(",", ":")).encode()
        req = urllib.request.Request(self.url, data=body, method="POST", headers=self._headers())
        try:
            resp = urllib.request.urlopen(req, timeout=self.request_timeout_s)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            e.close()
            if e.code == 404 and self.session_id and not _retried and msg.get("method") != "initialize":
                self._initialize()  # session expired: start a new one and retry once
                return self._post(msg, _retried=True)
            self._fail(msg, f"HTTP {e.code} from MCP server {self.name!r}: {detail}")
            return
        except (urllib.error.URLError, OSError) as e:
            self._fail(msg, f"cannot reach MCP server {self.name!r}: {getattr(e, 'reason', e)}")
            return
        rid = msg.get("id") if "method" in msg else None
        if rid is not None:
            self._inflight[rid] = resp
        try:
            self._read_response(msg, resp)
        except OSError as e:
            if rid is not None and rid in self._inflight:  # not abandoned: the stream broke or went quiet
                self._fail(msg, f"MCP server {self.name!r} stream failed: {e}")
        finally:
            if rid is not None:
                self._inflight.pop(rid, None)
        if msg.get("method") == "initialize":
            self.protocol_version = PROTOCOL_VERSION

    def _read_response(self, msg: dict, resp) -> None:
        with resp:
            if msg.get("method") == "initialize":
                self.session_id = resp.headers.get("Mcp-Session-Id") or None
            ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip()
            if resp.status == 202 or "id" not in msg or "method" not in msg:
                return  # notification or response accepted
            if ctype == "text/event-stream":
                self._read_sse(resp)
            else:
                raw = resp.read()
                if raw.strip():
                    self._dispatch(json.loads(raw))

    def _read_sse(self, resp) -> None:
        data: list[str] = []
        for raw in resp:
            line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
            if line == "":
                if data:
                    try:
                        self._dispatch(json.loads("\n".join(data)))
                    except json.JSONDecodeError:
                        pass
                    data = []
                continue
            if line.startswith("data:"):
                data.append(line[5:].lstrip(" "))
        if data:
            try:
                self._dispatch(json.loads("\n".join(data)))
            except json.JSONDecodeError:
                pass

    def _fail(self, msg: dict, text: str) -> None:
        """Turn a transport failure into an error response for a request; raise for a notification."""
        if "id" in msg and "method" in msg:
            self._dispatch({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32000, "message": text}})
        else:
            raise MCPError(text)
