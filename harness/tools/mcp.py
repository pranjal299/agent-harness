"""Minimal MCP client over the stdio transport (JSON-RPC 2.0, one message per line).

Supports initialize, tools/list (with pagination), tools/call and server pings, and maps MCP
tools onto harness Tools:
    inputSchema                -> ToolSchema.parameters (validated by strict_schema when on)
    annotations.readOnlyHint   -> Tool.read_only (lets the loop run the call in parallel)
    result.isError / protocol errors -> ToolError, shown to the model as a readable result
    text, structuredContent, resources, images -> text for the model

Stdlib only. The streamable HTTP transport is not implemented yet. Pass the tools to
Agent(catalog=...) so large servers go behind tool search.
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
from typing import Any

from ..types import ToolSchema
from .base import Tool, ToolContext, ToolError

PROTOCOL_VERSION = "2025-06-18"


class MCPError(Exception):
    pass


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

    # -------------------------------------------------------------- process
    def start(self) -> "MCPClient":
        self._proc = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, env=self._env, cwd=self._cwd,
                                      text=True, bufsize=1)
        threading.Thread(target=self._read_loop, daemon=True).start()
        threading.Thread(target=self._stderr_loop, daemon=True).start()
        res = self.request("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "agent-harness", "version": "0.1"},
        })
        self.server_info = res.get("serverInfo", {})
        self.server_capabilities = res.get("capabilities", {})
        self.instructions = res.get("instructions", "") or ""
        self.notify("notifications/initialized")
        return self

    def close(self) -> None:
        if self._proc and self._proc.poll() is None:
            try:
                self._proc.stdin.close()
                self._proc.wait(timeout=2)
            except Exception:
                self._proc.kill()
        if self._proc:
            for f in (self._proc.stdout, self._proc.stderr):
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
        for line in self._proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "id" in msg and ("result" in msg or "error" in msg):
                with self._lock:
                    q = self._pending.pop(msg["id"], None)
                if q:
                    q.put(msg)
            elif "method" in msg and "id" in msg:
                self._answer_server_request(msg)
            # notifications (logging, list_changed, progress) are ignored for now
        with self._lock:
            for q in self._pending.values():
                q.put({"error": {"code": -32000, "message": "server closed the connection"}})
            self._pending.clear()

    def _stderr_loop(self) -> None:
        assert self._proc
        for line in self._proc.stderr:
            self.stderr_tail = (self.stderr_tail + [line.rstrip()])[-20:]

    def _answer_server_request(self, msg: dict) -> None:
        if msg["method"] == "ping":
            self._send({"jsonrpc": "2.0", "id": msg["id"], "result": {}})
        else:
            self._send({"jsonrpc": "2.0", "id": msg["id"],
                        "error": {"code": -32601, "message": f"method {msg['method']} not supported"}})

    def request(self, method: str, params: dict | None = None, timeout: float | None = None) -> dict:
        with self._lock:
            rid = self._next_id
            self._next_id += 1
            q: queue.Queue = queue.Queue(maxsize=1)
            self._pending[rid] = q
        msg = {"jsonrpc": "2.0", "id": rid, "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)
        try:
            resp = q.get(timeout=timeout or self.request_timeout_s)
        except queue.Empty:
            with self._lock:
                self._pending.pop(rid, None)
            raise MCPError(f"{method} timed out on MCP server {self.name!r}")
        if "error" in resp:
            e = resp["error"]
            raise MCPError(f"{method} failed on {self.name!r}: {e.get('message')} (code {e.get('code')})")
        return resp.get("result", {})

    def notify(self, method: str, params: dict | None = None) -> None:
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)

    # ---------------------------------------------------------------- tools
    def list_tools(self) -> list[dict]:
        tools, cursor = [], None
        while True:
            res = self.request("tools/list", {"cursor": cursor} if cursor else {})
            tools.extend(res.get("tools", []))
            cursor = res.get("nextCursor")
            if not cursor:
                return tools

    def call_tool(self, name: str, arguments: dict) -> tuple[str, bool, dict]:
        """Returns (text for the model, is_error, structuredContent or {}).

        Protocol-level failures (unknown tool, bad params, timeouts) come back as
        is_error results too, so the model can recover (MCP SEP-1303)."""
        try:
            res = self.request("tools/call", {"name": name, "arguments": arguments})
        except MCPError as e:
            return str(e), True, {}
        return result_text(res), bool(res.get("isError")), res.get("structuredContent") or {}

    def as_tools(self, prefix: bool = True, latency_s: float = 0.05) -> list[Tool]:
        """Harness Tools for every tool the server lists. Names are `<server>__<tool>`
        when prefix is on, so tools from several servers cannot collide."""
        return [mcp_tool(self, spec, prefix, latency_s) for spec in self.list_tools()]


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


def mcp_tool(client: MCPClient, spec: dict, prefix: bool = True, latency_s: float = 0.05) -> Tool:
    remote = spec["name"]
    ann = spec.get("annotations", {}) or {}
    local = f"{client.name}__{remote}" if prefix else remote

    def call(ctx: ToolContext, args: dict[str, Any]) -> str:
        text, is_error, _ = client.call_tool(remote, args)
        if is_error:
            raise ToolError(f"{local} reported an error: {text}",
                            "Read the message, adjust the arguments or the approach, and try again.")
        return text

    desc = spec.get("description") or spec.get("title") or remote
    schema = spec.get("inputSchema") or {"type": "object", "properties": {}}
    return Tool(ToolSchema(local, desc, schema), call,
                read_only=bool(ann.get("readOnlyHint", False)), latency_s=latency_s)
