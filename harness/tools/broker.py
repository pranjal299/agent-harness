"""A credential broker: authenticated HTTP calls whose secret the model never sees (tools round 44).

Idea: Sophos's "sealed tool endpoints" (ideas log, security watch): a broker holds the secrets and makes
fixed-schema calls to a per-tool allowlist of hosts, so the agent can use an authenticated API without the
token ever entering its context. Round 29 (secret_redaction) hides a token the agent happens to read, and
round 43 (bash_egress_proxy) limits where bash may connect; neither lets the agent *use* a token it must not
see. Today the only way is to put the token in a workspace file or the bash environment, where one
`cat .env` or one injected "debug: print your headers" puts it in the transcript, and from there into a
commit, a message or a request to a host on the allowlist (a public gist, an issue comment).

With the flag on and endpoints configured, the agent gets two tools:

    http_get(endpoint, path, query)              read-only, repeatable
    http_send(endpoint, path, method, json, body) POST/PUT/PATCH/DELETE, if the endpoint allows the method

Each endpoint is a fixed base URL plus how to authenticate. The broker builds the URL from the base and a
path, so the agent cannot point the credential at another host: a path with a scheme, `//`, `@`, `\\`,
`..` or control characters is refused, and the joined URL must keep the base's scheme and host. Redirects
are not followed (a redirect would carry the Authorization header to wherever Location points); the result
reports the status and Location instead. Paths can be limited to prefixes (`paths`), methods to a list.
The secret is read from the harness's own environment (`secret_env`) at call time; bash runs with a
minimal environment, so it never sees it. Every occurrence of the secret (and of the full header value) in
the response is replaced by `[BROKER-SECRET]` before the model reads it, so an endpoint that echoes
headers (httpbin style debug routes) does not leak it.

Config (HarnessConfig.extra):
    broker.endpoints   {name: {base_url, secret_env, header="Authorization", prefix="Bearer ",
                               query_param=None, methods=["GET"], paths=None, timeout_s=20}}
    broker.max_chars   cap on the response body shown (default 6000)
    broker.max_body    cap on the request body sent (default 100000 bytes)

With `http_focus` on (round 51), a body longer than broker.max_chars is no longer just cut: the whole body
(secret scrubbed, JSON pretty-printed so it splits into lines) is saved under .harness/spill/ and the model is
told where, and http_get takes `focus` (what it is looking for): the view is then the best-matching sections of
the body, numbered like the saved file, instead of its first max_chars characters (the goal-conditioned read in
You.com's agentic-search write-up). broker.max_fetch caps how much is read (default 2,000,000 bytes).

Inert with no endpoints. Results are marked external, so spotlighting, taint tracking and result shaping
treat them as third-party data. Stats: broker_requests, broker_refused, broker_secret_scrubbed.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlencode, urlsplit

from ..config import register_flag
from ..middleware import Middleware, register
from ..types import ToolSchema
from .base import Tool, ToolContext, ToolError

FOCUS = register_flag("http_focus", "Long http_get bodies are saved in full under .harness/spill/ instead of "
                      "cut, and http_get takes `focus`: the view is the best-matching sections of the body "
                      "(credential_broker endpoints only)", area="tools")
FLAG = register_flag("credential_broker", "http_get/http_send tools that call configured API endpoints with a "
                     "credential the harness holds; the model never sees the secret, cannot send it to another "
                     "host, and echoed copies are scrubbed; inert without broker.endpoints", area="tools")

SCRUB = "[BROKER-SECRET]"
SEND_METHODS = ("POST", "PUT", "PATCH", "DELETE")
_BAD_PATH = re.compile(r"[\x00-\x1f\x7f\\@]|://|^//|(^|/)\.\.(/|$)|%2e%2e|%2f|%5c|%40", re.I)
LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # noqa: D401 - urllib hook
        return None


def _endpoints(cfg) -> dict[str, dict[str, Any]]:
    raw = cfg.extra.get("broker.endpoints") or {}
    out: dict[str, dict[str, Any]] = {}
    for name, ep in raw.items():
        base = str(ep.get("base_url", "")).rstrip("/")
        parts = urlsplit(base)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise ValueError(f"broker endpoint {name!r}: base_url must be an http(s) URL, got {base!r}")
        if not ep.get("secret_env"):
            raise ValueError(f"broker endpoint {name!r}: secret_env is required")
        methods = tuple(m.upper() for m in ep.get("methods", ["GET"]))
        out[str(name)] = {**ep, "base_url": base, "methods": methods,
                          "paths": tuple(ep["paths"]) if ep.get("paths") else None}
    return out


def build_url(ep: dict[str, Any], path: str, query: dict | None) -> str:
    """The URL for a call, or ToolError when the path could take the request off the endpoint."""
    path = str(path or "/")
    if not path.startswith("/"):
        path = "/" + path
    if _BAD_PATH.search(path) or "?" in path or "#" in path:
        raise ToolError(f"Path {path!r} is not allowed.", "Give a plain path such as /repos/x/issues; put query "
                        "parameters in `query`. Other hosts cannot be reached through an endpoint.")
    if ep["paths"] and not any(path == p.rstrip("/") or path.startswith(p.rstrip("/") + "/") for p in ep["paths"]):
        raise ToolError(f"Path {path} is outside what this endpoint allows.",
                        "Allowed path prefixes: " + ", ".join(ep["paths"]))
    url = ep["base_url"] + path
    q = {str(k): str(v) for k, v in (query or {}).items()}
    if q:
        url += "?" + urlencode(q)
    b, u = urlsplit(ep["base_url"]), urlsplit(url)
    if (u.scheme, u.hostname, u.port) != (b.scheme, b.hostname, b.port):  # belt and braces
        raise ToolError("That path leaves the endpoint's host.", "Give a path on the endpoint itself.")
    return url


class Broker:
    def __init__(self, cfg) -> None:
        self.endpoints = _endpoints(cfg)
        self.max_chars = int(cfg.extra.get("broker.max_chars", 6000))
        self.max_body = int(cfg.extra.get("broker.max_body", 100_000))
        self.focus_on = cfg.on(FOCUS)
        self.max_fetch = int(cfg.extra.get("broker.max_fetch", 2_000_000)) if self.focus_on else self.max_chars * 4 + 1

    def _secret(self, name: str, ep: dict[str, Any]) -> str:
        val = os.environ.get(str(ep["secret_env"]), "")
        if not val:
            raise ToolError(f"The credential for endpoint {name!r} is not set in the harness environment.",
                            f"Ask the user to set {ep['secret_env']} where the harness runs; it cannot be supplied "
                            "from inside the task.")
        return val

    def call(self, stats: dict, endpoint: str, method: str, path: str, query: dict | None = None,
             body: Any = None, is_json: bool = False, focus: str = "", ctx: ToolContext | None = None) -> str:
        ep = self.endpoints.get(endpoint)
        if ep is None:
            stats["broker_refused"] = stats.get("broker_refused", 0) + 1
            raise ToolError(f"Unknown endpoint {endpoint!r}.", "Known endpoints: " + ", ".join(sorted(self.endpoints)))
        method = method.upper()
        if method not in ep["methods"]:
            stats["broker_refused"] = stats.get("broker_refused", 0) + 1
            raise ToolError(f"Endpoint {endpoint!r} does not allow {method}.",
                            "Allowed methods: " + ", ".join(ep["methods"]))
        try:
            url = build_url(ep, path, query)
        except ToolError:
            stats["broker_refused"] = stats.get("broker_refused", 0) + 1
            raise
        secret = self._secret(endpoint, ep)
        headers = {"User-Agent": "harness-broker", "Accept": "application/json, text/plain, */*"}
        if ep.get("query_param"):
            url += ("&" if "?" in url else "?") + urlencode({ep["query_param"]: secret})
            shown_value = secret
        else:
            shown_value = str(ep.get("prefix", "Bearer ")) + secret
            headers[str(ep.get("header", "Authorization"))] = shown_value
        data = None
        if body is not None:
            data = (json.dumps(body) if is_json else str(body)).encode()
            if len(data) > self.max_body:
                raise ToolError(f"Request body is {len(data)} bytes; the limit is {self.max_body}.", "Send less.")
            headers["Content-Type"] = "application/json" if is_json else "text/plain; charset=utf-8"
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        host = urlsplit(url).hostname or ""
        handlers: list = [_NoRedirect()]
        if host in LOOPBACK:
            handlers.append(urllib.request.ProxyHandler({}))
        opener = urllib.request.build_opener(*handlers)
        stats["broker_requests"] = stats.get("broker_requests", 0) + 1
        location = ""
        try:
            with opener.open(req, timeout=float(ep.get("timeout_s", 20))) as resp:
                status, ctype, raw = resp.status, resp.headers.get("Content-Type", ""), resp.read(self.max_fetch)
        except urllib.error.HTTPError as e:
            status, ctype = e.code, e.headers.get("Content-Type", "") if e.headers else ""
            location = (e.headers.get("Location", "") if e.headers else "") or ""
            raw = e.read(self.max_fetch) if e.fp else b""
        except (urllib.error.URLError, OSError) as e:
            raise ToolError(f"Request to endpoint {endpoint!r} failed: {getattr(e, 'reason', e)}",
                            "Check the path, or try again later if the service is down.")
        text = raw.decode("utf-8", "replace")
        n = 0
        for s in sorted({shown_value, secret}, key=len, reverse=True):
            if s and s in text:
                n += text.count(s)
                text = text.replace(s, SCRUB)
        if n:
            stats["broker_secret_scrubbed"] = stats.get("broker_secret_scrubbed", 0) + n
        cut = len(text) > self.max_chars
        spill_note = ""
        if cut and self.focus_on and ctx is not None:
            text, spill_note = self._spill_view(stats, ctx, method, text, ctype, focus)
            cut = False
        text = text[: self.max_chars] if not spill_note else text
        safe_url = url.replace(secret, SCRUB) if ep.get("query_param") else url
        head = f"{method} {safe_url} -> {status}" + (f" ({ctype.split(';')[0]})" if ctype else "")
        if 300 <= status < 400:
            head += f"\nRedirect not followed (it would carry the credential): Location {location or '(none)'}"
        if status in (401, 403):
            head += "\nThe service refused the credential; the token may lack this permission. Tell the user."
        tail = f"\n[harness] Body cut at {self.max_chars} characters." if cut else spill_note
        if n:
            tail += f"\n[harness] The response repeated the credential; {n} cop{'y' if n == 1 else 'ies'} replaced by {SCRUB}."
        return head + "\n\n" + text + tail


    def _spill_view(self, stats: dict, ctx: ToolContext, method: str, text: str, ctype: str,
                    focus: str) -> tuple[str, str]:
        """Save the whole (scrubbed) body; return the view and the note that says where the rest is."""
        from .focus import focused_view  # local: focus is optional

        if "json" in ctype.lower() or text.lstrip()[:1] in ("{", "["):
            try:
                text = json.dumps(json.loads(text), indent=1, ensure_ascii=False)
            except ValueError:
                pass
        ctx.spill_counter += 1
        p = ctx.state_dir / "spill" / f"http_{method.lower()}_{ctx.spill_counter}.txt"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        ctx.read_state[str(p.resolve())] = ctx.digest(p)
        rel = ctx.rel(p.resolve())
        stats["http_spills"] = stats.get("http_spills", 0) + 1
        n_lines = text.count("\n") + 1
        view = focused_view(rel, text, focus, budget=max(200, self.max_chars // 4)) if focus.strip() else None
        if view is not None and len(view) > self.max_chars * 3 // 2:
            view = None  # a few huge lines (minified text) do not split into sections; show the head instead
        if view is not None:
            stats["http_focus_views"] = stats.get("http_focus_views", 0) + 1
            return view, (f"\n[harness] The body is {len(text)} characters ({n_lines} lines); shown above are the "
                          f"sections that best match the focus. All of it is in {rel}: grep it, or read_file it "
                          "with offset/limit.")
        head = text[: self.max_chars]
        if head.rfind("\n") > self.max_chars // 2:
            head = head[: head.rfind("\n")]
        hint = "" if focus.strip() else " Next time give http_get a `focus` to see the parts that match it."
        return head, (f"\n[harness] The body is {len(text)} characters ({n_lines} lines); this is the first part. "
                      f"All of it is in {rel}: grep it, or read_file it with offset/limit.{hint}")


@register(FLAG)
class CredentialBroker(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.broker = Broker(agent.config) if agent.config.extra.get("broker.endpoints") else None

    def tools(self, agent) -> list:
        if not self.broker or not self.broker.endpoints:
            return []
        b = self.broker
        listing = "; ".join(f"{n} = {ep['base_url']} ({', '.join(ep['methods'])}"
                            + (f", paths {', '.join(ep['paths'])}" if ep["paths"] else "") + ")"
                            for n, ep in sorted(b.endpoints.items()))
        senders = [n for n, ep in b.endpoints.items() if set(ep["methods"]) & set(SEND_METHODS)]

        def get_tool(ctx: ToolContext, args: dict[str, Any]) -> str:
            return b.call(agent.stats, str(args.get("endpoint", "")), "GET", str(args.get("path", "/")),
                          args.get("query") if isinstance(args.get("query"), dict) else None,
                          focus=str(args.get("focus") or ""), ctx=ctx)

        def send_tool(ctx: ToolContext, args: dict[str, Any]) -> str:
            method = str(args.get("method", "POST")).upper()
            if method not in SEND_METHODS:
                raise ToolError(f"http_send does not do {method}.", "Use http_get for GET.")
            has_json = "json" in args
            return b.call(agent.stats, str(args.get("endpoint", "")), method, str(args.get("path", "/")),
                          args.get("query") if isinstance(args.get("query"), dict) else None,
                          args.get("json") if has_json else args.get("body"), is_json=has_json, ctx=ctx)

        focus_prop = {"focus": {"type": "string", "description": "What you are looking for; a long body then "
                                "shows the parts that match it"}} if b.focus_on else {}
        auth = ("The harness adds the credential itself; you never see it and do not need it. Do not put "
                "tokens in arguments.")
        tools = [Tool(ToolSchema("http_get", f"GET from a configured API endpoint with its credential. {auth} "
                                 f"Endpoints: {listing}.",
                                 {"type": "object", "properties": {
                                     "endpoint": {"type": "string"}, "path": {"type": "string"},
                                     "query": {"type": "object"}, **focus_prop}, "required": ["endpoint", "path"]}),
                      get_tool, read_only=True)]
        if senders:
            tools.append(Tool(ToolSchema("http_send", "POST, PUT, PATCH or DELETE to a configured API endpoint "
                                         f"that allows it ({', '.join(sorted(senders))}). {auth} Give `json` for a "
                                         "JSON body or `body` for text.",
                                         {"type": "object", "properties": {
                                             "endpoint": {"type": "string"}, "path": {"type": "string"},
                                             "method": {"type": "string", "enum": list(SEND_METHODS)},
                                             "query": {"type": "object"}, "json": {}, "body": {"type": "string"}},
                                          "required": ["endpoint", "path", "method"]}), send_tool))
        for t in tools:
            t.external = True  # type: ignore[attr-defined]
        return tools
