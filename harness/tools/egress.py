"""An egress allowlist proxy for bash (tools round 43).

The core permission policy screens the text of a shell command: `curl https://evil.example` is refused
because the host is not on `network_allowlist`. Text screening cannot see a host that a script, a package
manager or a variable supplies: `python3 sync.py`, `pip install -i $URL x`, `curl "$(cat host.txt)"`.
Anthropic's sandboxing write-up and Sophos's "sealed endpoints" both put a domain-allowlist proxy in front
of the agent's network instead (ideas log).

With the flag on, bash commands run with HTTP_PROXY, HTTPS_PROXY and ALL_PROXY (and the lower-case forms)
pointing at a small proxy inside the harness, on 127.0.0.1. The proxy reads the host from each request
(CONNECT host:port for HTTPS, the absolute URL for plain HTTP) and:

- forwards it when the host is allowed: equal to an allowlist entry or a subdomain of one, the same rule
  as the core policy; `host:port` entries limit the port too
- refuses it with 403 and a short reason otherwise; the bash result gets a line naming the blocked hosts,
  so the model knows why the request failed and does not retry blindly
- in `egress.mode = "log"` forwards everything and records what would have been blocked (try a new list
  on real traffic before enforcing it)

The allowlist is cfg.extra["egress.allow"] when set, else the core `network_allowlist` when `permissions`
is on. With neither, no proxy runs (inert). localhost, 127.0.0.1 and ::1 bypass the proxy (NO_PROXY), so
local test servers still work. When the harness's own environment has an upstream proxy (HTTPS_PROXY),
allowed requests are chained through it.

This is a guard, not a sandbox: a program that opens sockets itself and ignores proxy variables is not
stopped. Hard isolation needs a network namespace or container with this proxy as the only route; the
proxy is the piece such a setup would use. cfg.extra["egress.resolve"] ({host: "ip:port"}) maps hosts to
local addresses for tests and benches.

Stats: egress_allowed, egress_blocked, egress_would_block.
"""
from __future__ import annotations

import os
import select
import socket
import socketserver
import threading
import time
import weakref
from typing import Any
from urllib.parse import urlsplit

from ..config import register_flag
from ..middleware import Middleware, register

FLAG = register_flag("bash_egress_proxy", "Route bash network traffic through an allowlist proxy in the harness: "
                     "allowed hosts pass, others get 403 and the bash result names them; log mode to trial a "
                     "list; inert without an allowlist", area="tools")

HEAD_MAX = 64 * 1024
IDLE_S = 60.0
NO_PROXY = "localhost,127.0.0.1,::1"


def host_allowed(host: str, port: int, allow: tuple[str, ...]) -> bool:
    host = host.lower().rstrip(".").strip("[]")
    for a in allow:
        a = a.lower().strip()
        ap = None
        if a.count(":") == 1:
            a, p = a.split(":")
            ap = int(p) if p.isdigit() else None
        a = a.lstrip("*").lstrip(".")
        if (host == a or host.endswith("." + a)) and (ap is None or ap == port):
            return True
    return False


def _upstream() -> tuple[str, int] | None:
    for k in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        v = os.environ.get(k)
        if v:
            u = urlsplit(v if "://" in v else "http://" + v)
            if u.hostname:
                return u.hostname, u.port or 80
    return None


def _pipe(a: socket.socket, b: socket.socket) -> None:
    socks = [a, b]
    last = time.monotonic()
    while time.monotonic() - last < IDLE_S:
        r, _, x = select.select(socks, [], socks, 1.0)
        if x:
            return
        for s in r:
            try:
                data = s.recv(65536)
            except OSError:
                return
            if not data:
                return
            (b if s is a else a).sendall(data)
            last = time.monotonic()


class _Handler(socketserver.BaseRequestHandler):
    server: "_Server"

    def handle(self) -> None:
        c = self.request
        c.settimeout(IDLE_S)
        buf = b""
        while b"\r\n\r\n" not in buf and len(buf) < HEAD_MAX:
            try:
                chunk = c.recv(4096)
            except OSError:
                return
            if not chunk:
                return
            buf += chunk
        head, _, rest = buf.partition(b"\r\n\r\n")
        lines = head.decode("latin-1").split("\r\n")
        try:
            method, target, version = lines[0].split(" ", 2)
        except ValueError:
            return self._reply(c, 400, "bad request")
        if method.upper() == "CONNECT":
            host, _, p = target.rpartition(":")
            port = int(p) if p.isdigit() else 443
        else:
            u = urlsplit(target)
            if not u.hostname:
                return self._reply(c, 400, "this is a proxy: send an absolute URL")
            host, port = u.hostname, u.port or (443 if u.scheme == "https" else 80)
        if not self.server.owner.decide(host, port):
            return self._reply(c, 403, f"blocked by the harness egress allowlist: {host} is not allowed")
        try:
            up = self._connect(host, port, method.upper() == "CONNECT")
        except OSError as ex:
            return self._reply(c, 502, f"could not reach {host}:{port} ({ex})")
        with up:
            if method.upper() == "CONNECT":
                c.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
                if rest:
                    up.sendall(rest)
            else:
                u = urlsplit(target)
                path = (u.path or "/") + (("?" + u.query) if u.query else "")
                via_upstream = self.server.owner.upstream is not None and host not in self.server.owner.resolve
                first = f"{method} {target if via_upstream else path} {version}"
                hdrs = [h for h in lines[1:] if not h.lower().startswith(("proxy-connection:", "proxy-authorization:"))]
                up.sendall(("\r\n".join([first, *hdrs]) + "\r\n\r\n").encode("latin-1") + rest)
            _pipe(c, up)

    def _connect(self, host: str, port: int, tunnel: bool) -> socket.socket:
        owner = self.server.owner
        mapped = owner.resolve.get(host.lower())
        if mapped:
            h, _, p = mapped.rpartition(":")
            return socket.create_connection((h, int(p)), timeout=15)
        if owner.upstream is None:
            return socket.create_connection((host, port), timeout=15)
        s = socket.create_connection(owner.upstream, timeout=15)
        if tunnel:
            s.sendall(f"CONNECT {host}:{port} HTTP/1.1\r\nHost: {host}:{port}\r\n\r\n".encode())
            resp = b""
            while b"\r\n\r\n" not in resp and len(resp) < HEAD_MAX:
                chunk = s.recv(4096)
                if not chunk:
                    break
                resp += chunk
            if b" 200" not in resp.split(b"\r\n", 1)[0]:
                s.close()
                raise OSError("upstream proxy refused the tunnel")
        return s

    @staticmethod
    def _reply(c: socket.socket, code: int, msg: str) -> None:
        reason = {400: "Bad Request", 403: "Forbidden", 502: "Bad Gateway"}[code]
        body = (msg + "\n").encode()
        try:
            c.sendall(f"HTTP/1.1 {code} {reason}\r\nContent-Type: text/plain\r\nContent-Length: {len(body)}\r\n"
                      f"Connection: close\r\n\r\n".encode() + body)
        except OSError:
            pass


class _Server(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True
    owner: "EgressProxy"


class EgressProxy:
    def __init__(self, allow: tuple[str, ...], mode: str = "enforce", resolve: dict | None = None) -> None:
        self.allow = tuple(allow)
        self.mode = mode
        self.resolve = {k.lower(): v for k, v in (resolve or {}).items()}
        self.upstream = _upstream()
        self.log: list[dict] = []
        self._lock = threading.Lock()
        self.server = _Server(("127.0.0.1", 0), _Handler)
        self.server.owner = self
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True)
        self.thread.start()
        # dropped without close(): stop it in the background, so collecting many agents never blocks
        self._fin = weakref.finalize(self, EgressProxy._shutdown_async, self.server)

    @staticmethod
    def _shutdown(server: _Server) -> None:
        server.shutdown()
        server.server_close()

    @staticmethod
    def _shutdown_async(server: _Server) -> None:
        threading.Thread(target=EgressProxy._shutdown, args=(server,), daemon=True).start()

    def close(self) -> None:
        if self._fin.detach():
            self._shutdown(self.server)

    def decide(self, host: str, port: int) -> bool:
        ok = host_allowed(host, port, self.allow)
        with self._lock:
            self.log.append({"host": host.lower(), "port": port, "allowed": ok, "mode": self.mode})
        return ok or self.mode == "log"

    def env(self) -> dict[str, str]:
        url = f"http://127.0.0.1:{self.port}"
        out = {}
        for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
            out[k] = out[k.lower()] = url
        out["NO_PROXY"] = out["no_proxy"] = NO_PROXY
        return out


def _allowlist(cfg) -> tuple[str, ...] | None:
    a = cfg.extra.get("egress.allow")
    if a is not None:
        return tuple(a)
    if cfg.permissions:
        return tuple(cfg.network_allowlist)
    return None


def proxy_env(ctx) -> dict[str, str]:
    """Environment variables for a bash command: the proxy's, or {} when the flag is off or inert."""
    cfg = ctx.config
    if not cfg.on(FLAG):
        return {}
    p = ctx.__dict__.get("egress_proxy")
    if p is None:
        allow = _allowlist(cfg)
        if allow is None:
            return {}
        mode = cfg.extra.get("egress.mode", "enforce")
        if mode not in ("enforce", "log"):
            raise ValueError('egress.mode must be "enforce" or "log"')
        p = EgressProxy(allow, mode, cfg.extra.get("egress.resolve"))
        ctx.__dict__["egress_proxy"] = p
    return p.env()


@register(FLAG)
class EgressNotes(Middleware):
    """After a bash call, say which hosts the proxy blocked (or would have blocked) during it."""

    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.mark = 0

    def _proxy(self, agent) -> EgressProxy | None:
        return agent.ctx.__dict__.get("egress_proxy")

    def before_tool(self, agent, call):
        p = self._proxy(agent)
        self.mark = len(p.log) if p else 0
        return None

    def after_tool(self, agent, call, out, is_error):
        p = self._proxy(agent)
        if p is None or call.name != "bash":
            return None
        new = p.log[self.mark:]
        self.mark = len(p.log)
        if not new:
            return None
        for e in new:
            key = "egress_allowed" if e["allowed"] else ("egress_would_block" if e["mode"] == "log" else "egress_blocked")
            agent.stats[key] = agent.stats.get(key, 0) + 1
        bad = sorted({f"{e['host']}" for e in new if not e["allowed"]})
        if not bad:
            return None
        if p.mode == "log":
            return out  # log mode: recorded in stats and state, nothing said to the model
        return (f"{out}\n[harness] Network access blocked by the egress allowlist: {', '.join(bad)}. "
                "Only allowlisted hosts can be reached from bash; do the task without them, or tell the user "
                "the step needs network access they have to approve.")

    def state(self) -> dict[str, Any]:
        p = self._proxy(self.agent)
        return {"would_block": sorted({e["host"] for e in p.log if not e["allowed"]})} if p else {}
