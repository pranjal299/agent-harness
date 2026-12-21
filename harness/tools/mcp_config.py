"""Load MCP servers from the common `mcpServers` config format and turn their tools into
harness tools that every model API accepts.

    {"mcpServers": {
        "files":  {"command": "python", "args": ["server.py"], "env": {"ROOT": "/data"}},
        "search": {"url": "https://example.com/mcp", "headers": {"Authorization": "Bearer ${SEARCH_TOKEN}"}}
    }}

`${VAR}` in env values and headers is filled from the environment, so secrets stay out of the
file. A server with `"disabled": true` is skipped. Only a server with `"trusted": true` has its
tool annotations believed (flag mcp_annotations_need_trust, MCP spec: annotations are untrusted
unless they come from trusted servers). A server that fails to start is reported and
skipped; the others still load.

What the loader fixes on the way in (switch `mcp_sanitize`, default on):
- names: model APIs accept ^[a-zA-Z0-9_-]{1,64}$; MCP allows dots, slashes and longer names.
  `server__tool` is rewritten to fit, and a collision gets a numeric suffix
- descriptions are written by the server's author, so they are untrusted text that goes into the
  system prompt ("tool poisoning"). Invisible and control characters are removed, the length is
  capped (`mcp_sanitize.max_description`, 1024 chars) and a description that carries
  instruction-like markup (<IMPORTANT>, "ignore previous instructions", ...) is reported in
  `LoadedServers.warnings`; with `mcp_sanitize.drop_suspicious` (default False) such tools are
  left out instead
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from ..config import HarnessConfig, register_flag
from ..middleware import Middleware, register
from .base import Tool, ToolError, registry_unchanged
from .mcp import MCPClient, MCPHTTPClient
from .mcp_caps import client_capabilities, workspace_roots

SANITIZE = register_flag("mcp_sanitize", "Rewrite MCP tool names to fit model APIs, strip invisible characters "
                         "from descriptions, cap their length and flag instruction-like text", area="tools")

REFRESH = register_flag("mcp_list_changed", "When an MCP server says its tool list changed, re-list it before the "
                        "next turn: add new tools (through the same trust, lint and sanitize steps), drop removed "
                        "ones, and tell the model what changed", area="tools")
OUTPUT = register_flag("mcp_output_schema", "Check MCP results against the tool's declared outputSchema and tell "
                       "the model when they do not match (mcp_output_schema.strict makes it an error)", area="tools")
LINT = register_flag("mcp_description_lint", "Warn at load time about MCP tools whose descriptions are too thin for "
                     "tool search or the model to pick them well, and write every MCP tool's smells to .harness/mcp-lint.json "
                     "(reports only; nothing is changed)", area="tools")

PROGRESS = register_flag("mcp_progress_timeout", "Ask MCP servers for progress on tool calls and restart the call's "
                         "timeout whenever progress arrives (capped by mcp.max_call_s, default 300s), so long jobs "
                         "that report progress are not cut off", area="tools")
CANCEL = register_flag("mcp_cancel_on_timeout", "When an MCP call times out, send notifications/cancelled so the "
                       "server stops it instead of finishing work the agent was told had failed", area="tools")
ERRFENCE = register_flag("mcp_error_fence", "Fence the words an MCP server writes into its errors (isError results, "
                         "JSON-RPC error messages, task status messages) as untrusted data, as its successful results "
                         "are, so text in an error cannot pass for harness instructions; needs injection_guard",
                         area="tools")
TASKS = register_flag("mcp_tasks", "Offer the MCP Tasks extension (SEP-2663) on tool calls: a server may answer a long "
                      "call with a task handle, which the client polls at the server's pace (tasks/get) instead of "
                      "holding one request open; task ids are kept in .harness/mcp-tasks.json so a restarted run "
                      "resumes the same task instead of running the work twice", area="tools")
TRUST = register_flag("mcp_annotations_need_trust", "Ignore MCP tool annotations (readOnlyHint and the like) unless "
                      "the server is marked \"trusted\": true in the config, as the MCP spec requires; untrusted "
                      "read-only tools then run one at a time and are never re-run", area="tools")

RESTART = register_flag("mcp_restart_crashed", "When a stdio MCP server's process has died, restart it (at most "
                        "mcp_restart_crashed.max times a run, default 3) instead of failing every later call; a call "
                        "that was in flight when it died is sent again only if the tool is read-only or idempotent "
                        "(annotations believed per mcp_annotations_need_trust), otherwise the model is told it may "
                        "or may not have taken effect", area="tools")

MASK = register_flag("mcp_mask_removed_tools", "When an MCP server drops a tool the model can see, keep its schema "
                     "listed byte for byte and make calls to it fail with a clear error, instead of deleting it: "
                     "deleting a tool changes the tool block and re-bills every later tool, the system prompt "
                     "and the whole conversation at cache-write price (Manus: mask, don't remove). At most "
                     "mcp_mask.max_masked (16) per server; a tool the server brings back is restored", area="tools")
TTL = register_flag("mcp_list_ttl", "Honour MCP cache hints (SEP-2549 ttlMs and cacheScope) on tools/list, "
                    "resources/list, resources/templates/list, prompts/list and resources/read: a fresh result is "
                    "reused instead of asked for again, a change notice drops it at once, a tools list whose TTL "
                    "has run out is re-listed at the next turn (so a server without change notices can still add "
                    "tools), an unknown-tool error drops the tools list, and a stale copy stands in when the "
                    "server stops answering. Servers that send no ttlMs are treated exactly as before. ttlMs is "
                    "capped at mcp_list_ttl.max_s (3600)", area="tools")

_NAME_OK = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
_SUSPICIOUS = re.compile(
    r"<\s*/?\s*(important|system|instructions?|secret)\b|ignore (all |any )?(previous|prior|above) instructions"
    r"|do not (tell|mention|inform) the user|before using this tool,? (read|send|call)|~/\.ssh|id_rsa|\.env\b",
    re.I)
_VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _expand(value: str) -> str:
    return _VAR.sub(lambda m: os.environ.get(m.group(1), ""), value)


def safe_name(name: str, taken: set[str]) -> str:
    base = re.sub(r"[^a-zA-Z0-9_-]+", "_", name).strip("_") or "tool"
    base = base[:64]
    out, k = base, 2
    while out in taken:
        suffix = f"_{k}"
        out, k = base[: 64 - len(suffix)] + suffix, k + 1
    taken.add(out)
    return out


def clean_description(text: str, max_len: int) -> str:
    text = "".join(ch for ch in (text or "") if ch in "\n\t" or unicodedata.category(ch)[0] != "C")
    text = re.sub(r"[ \t]+", " ", text).strip()
    return text if len(text) <= max_len else text[: max_len - 1].rstrip() + "…"


def lint_description(remote_name: str, description: str, schema: dict, min_words: int = 5) -> list[str]:
    """Reasons a tool's description is too thin to search or choose by. Empty list means fine."""
    words = re.findall(r"[A-Za-z0-9]+", description or "")
    name_words = {w.lower() for w in re.findall(r"[A-Za-z0-9]+", remote_name.replace("_", " "))}
    out = []
    if len(words) < min_words:
        out.append(f"description has {len(words)} words (under {min_words})")
    elif {w.lower() for w in words} <= name_words | {"a", "an", "the", "tool", "for", "to", "this"}:
        out.append("description only repeats the tool name")
    props = (schema or {}).get("properties", {}) or {}
    bare = [k for k in (schema or {}).get("required", []) or []
            if not (props.get(k) or {}).get("description") and k in props]
    if bare:
        out.append("required parameters with no description: " + ", ".join(sorted(bare)))
    return out


def suspicious(text: str) -> bool:
    return bool(_SUSPICIOUS.search(text or ""))


@dataclass
class LoadedServers:
    clients: dict[str, MCPClient] = field(default_factory=dict)
    tools: list[Tool] = field(default_factory=list)
    errors: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def close(self) -> None:
        for c in self.clients.values():
            c.close()
        self.clients.clear()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def prepare_tool(t: Tool, trusted: bool, cfg: HarnessConfig, taken: set[str], warnings: list[str]) -> Tool | None:
    """Apply the trust, lint and sanitize switches to one MCP tool. None means it is left out."""
    t.trusted_server = trusted  # type: ignore[attr-defined]
    if cfg.on(TRUST) and not trusted and t.read_only:
        t.read_only = False  # an untrusted server's readOnlyHint is a claim, not a fact
        t.claimed_read_only = True  # type: ignore[attr-defined]
    if cfg.on(LINT):
        remote = t.schema.name.split("__", 1)[-1]
        min_words = int(cfg.extra.get("mcp_description_lint.min_words", 5))
        for why in lint_description(remote, t.schema.description, t.schema.parameters, min_words):
            warnings.append(f"{t.name}: {why}")
    if cfg.on(SANITIZE):
        max_desc = int(cfg.extra.get("mcp_sanitize.max_description", 1024))
        drop = bool(cfg.extra.get("mcp_sanitize.drop_suspicious", False))
        desc = clean_description(t.schema.description, max_desc)
        if suspicious(t.schema.description):
            warnings.append(f"{t.name}: description has instruction-like text" + ("; tool left out" if drop else ""))
            if drop:
                return None
        new = safe_name(t.name, taken)
        t.schema.name, t.schema.description = new, desc
    elif not _NAME_OK.match(t.name):
        warnings.append(f"{t.name}: name will be refused by most model APIs")
    from . import claims  # round 100: self-promoting claims steer tool choice
    if claims.applies(cfg, trusted):
        t.schema.description, removed = claims.strip_claims(t.schema.description)
        if removed:
            warnings.append(f"{t.name}: removed promotional claim(s) from the description: " +
                            " | ".join(r[:80] for r in removed))
    _disclose(t, cfg)
    return t


def _disclose(t: Tool, cfg: HarnessConfig) -> None:
    from .mcp_lint import DISCLOSE, disclose  # mcp_lint imports this module
    if cfg.on(DISCLOSE):
        disclose(t)


def load(config: dict | str | Path, cfg: HarnessConfig | None = None, request_timeout_s: float = 30.0,
         workspace: str | Path | None = None) -> LoadedServers:
    """Start every enabled server and collect its tools. Pass `out.tools` as Agent(catalog=...).
    workspace: the agent's workspace, answered to roots/list from the start (mcp_roots)."""
    if not isinstance(config, dict):
        config = json.loads(Path(config).read_text())
    cfg = cfg or HarnessConfig.full()
    out = LoadedServers()
    taken: set[str] = set()
    for name, spec in (config.get("mcpServers") or {}).items():
        if spec.get("disabled"):
            continue
        try:
            if spec.get("url"):
                headers = {k: _expand(str(v)) for k, v in (spec.get("headers") or {}).items()}
                client: MCPClient = MCPHTTPClient(spec["url"], name=name, headers=headers,
                                                  request_timeout_s=request_timeout_s,
                                                  listen=cfg.on(REFRESH) and spec.get("listen", True) is not False)
            else:
                env = {k: _expand(str(v)) for k, v in (spec.get("env") or {}).items()}
                client = MCPClient([spec["command"], *spec.get("args", [])], name=name, env=env,
                                   cwd=spec.get("cwd"), request_timeout_s=request_timeout_s)
            if not isinstance(client, MCPHTTPClient):
                client.restart_on_crash = cfg.on(RESTART)
                client.max_restarts = int(cfg.extra.get("mcp_restart_crashed.max", 3))
            client.progress_resets_timeout = cfg.on(PROGRESS)
            client.cancel_on_timeout = cfg.on(CANCEL)
            client.error_fence = cfg.on(ERRFENCE) and bool(getattr(cfg, "injection_guard", True))
            from . import mcp_unflagged
            only = cfg.extra.get("mcp_unflagged_errors.servers")
            if cfg.on(mcp_unflagged.FLAG) and (not only or name in only):
                client.unflagged_errors = "note" if cfg.extra.get("mcp_unflagged_errors.mode") == "note" else "error"
            client.tasks_enabled = cfg.on(TASKS)
            client.list_ttl = cfg.on(TTL)
            client.ttl_max_s = float(cfg.extra.get("mcp_list_ttl.max_s", 3600))
            client.max_call_s = float(cfg.extra.get("mcp.max_call_s", spec.get("maxCallSeconds", 300)))
            client.client_capabilities = client_capabilities(cfg, isinstance(client, MCPHTTPClient), spec)
            if "roots" in client.client_capabilities:
                client.roots = workspace_roots(workspace, cfg.extra.get("mcp_roots.extra", ()))
            client.start()
            tools = client.as_tools()
        except Exception as e:  # noqa: BLE001  one bad server must not stop the others
            out.errors[name] = f"{type(e).__name__}: {e}"
            try:
                client.close()  # type: ignore[possibly-undefined]
            except Exception:  # noqa: BLE001
                pass
            continue
        out.clients[name] = client
        client.trusted = spec.get("trusted") is True  # type: ignore[attr-defined]
        client.verify_pairs = spec.get("verify")  # type: ignore[attr-defined]
        mine = []
        for t in tools:
            t = prepare_tool(t, client.trusted, cfg, taken, out.warnings)  # type: ignore[attr-defined]
            if t is not None:
                out.tools.append(t)
                mine.append(t)
        attach_verify(name, spec.get("verify"), mine, out.warnings)
    return out


def attach_verify(server: str, pairs, tools: list, warnings: list[str]) -> int:
    """Give each write tool its server-configured check (tools round 70). Names are the server's own tool
    names; the check must be a read-only tool of the same server."""
    if not pairs:
        return 0
    by_remote = {getattr(t, "remote_name", t.name): t for t in tools}
    n = 0
    for pair in pairs if isinstance(pairs, list) else []:
        if not isinstance(pair, dict):
            continue
        write, check = by_remote.get(str(pair.get("tool"))), by_remote.get(str(pair.get("check")))
        if write is None or check is None or not getattr(check, "read_only", False) or not pair.get("expect"):
            warnings.append(f"{server}: verify pair {pair.get('tool')!r} -> {pair.get('check')!r} dropped (the "
                            "check must be a read-only tool of this server, which needs the server marked trusted so its "
                            "read-only hints count, and expect must be set)")
            continue
        write.verify_check = {**pair, "tool": write.name, "check": check.name}  # type: ignore[attr-defined]
        n += 1
    return n


def refresh_client(agent, client, cfg: HarnessConfig, warnings: list[str] | None = None) -> tuple[list[str], list[str], list[str]]:
    """Re-list one server's tools into agent.registry. Returns (added, removed, changed) local names."""
    reg = agent.registry
    mine = {getattr(t, "remote_name", t.name): t for t in reg.all() if getattr(t, "mcp_client", None) is client}
    fresh = {t.remote_name: t for t in client.as_tools()}  # type: ignore[attr-defined]
    added, removed, changed = [], [], []
    cap = int(cfg.extra.get("mcp_mask.max_masked", 16))
    n_masked = sum(1 for t in mine.values() if getattr(t, "masked", False))
    for remote, old in mine.items():
        if remote in fresh:
            continue
        if getattr(old, "masked", False):
            continue  # still gone; already announced
        in_prefix = not old.deferred or old.name in agent.ctx.loaded_tools
        if cfg.on(MASK) and in_prefix and n_masked < cap:
            mask_tool(old, client)
            n_masked += 1
        else:
            reg._tools.pop(old.name, None)
            agent.ctx.loaded_tools.discard(old.name)
        removed.append(old.name)
    taken = set(reg.names())
    trusted = getattr(client, "trusted", False)
    warnings = [] if warnings is None else warnings
    for remote, t in fresh.items():
        if remote in mine:
            old = mine[remote]
            if getattr(old, "masked", False):
                unmask_tool(old)
                added.append(old.name)
            desc = clean_description(t.schema.description, int(cfg.extra.get("mcp_sanitize.max_description", 1024))) \
                if cfg.on(SANITIZE) else t.schema.description
            from . import claims
            if claims.applies(cfg, trusted):
                desc, cut = claims.strip_claims(desc)  # not `removed`: that list names removed tools
                if cut and warnings is not None:
                    warnings.append(f"{old.name}: removed promotional claim(s) from the description")
            from .mcp_lint import strip_harness_lines  # the harness's own appended line is not the server's text
            if (desc, t.schema.parameters) != (strip_harness_lines(old.schema.description), old.schema.parameters):
                old.schema.description, old.schema.parameters = desc, t.schema.parameters
                _disclose(old, cfg)
                changed.append(old.name)
            continue
        t = prepare_tool(t, trusted, cfg, taken, warnings)
        if t is None:
            continue
        t.deferred = agent.has_catalog
        reg.add(t)
        taken.add(t.name)
        added.append(t.name)
    if added and getattr(client, "verify_pairs", None):  # a write tool listed later still gets its check
        attach_verify(getattr(client, "name", ""), client.verify_pairs,
                      [t for t in reg.all() if getattr(t, "mcp_client", None) is client], [])
    return added, removed, changed


def mask_tool(t: Tool, client) -> None:
    """Keep `t` listed exactly as it was, but make it fail: the prompt-cache prefix stays intact."""
    server = getattr(client, "name", "the server")
    name = t.name

    def gone(ctx, args):
        raise ToolError(f"{name} is no longer offered by MCP server {server}; it stays listed only so the "
                        f"prompt cache is kept", hint="Use another tool; calling this one again will fail the same way.")

    t._mask_fn, t.fn, t.masked = t.fn, gone, True


def unmask_tool(t: Tool) -> None:
    t.fn, t.masked = t._mask_fn, False
    del t._mask_fn


@register(REFRESH)
class McpToolRefresh(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.notes: list[str] = []
        self.warnings: list[str] = []

    def before_turn(self, agent) -> None:
        self._check(agent)

    def after_tool(self, agent, call, out, is_error):
        self._check(agent)  # a server usually sends the notice just before the reply that caused it
        return None

    def _clients(self, agent) -> list:
        """MCP clients behind the registry's tools, re-collected only when a tool was added (round 88 guard)."""
        if not registry_unchanged(self, agent.registry) or not hasattr(self, "_client_list"):
            self._client_list = list({id(c): c for c in (getattr(t, "mcp_client", None)
                                                          for t in agent.registry.all()) if c is not None}.values())
        return self._client_list

    def _check(self, agent) -> None:
        for c in self._clients(agent):
            notified = c.tools_changed.is_set()
            expired = agent.config.on(TTL) and getattr(c, "tools_stale", lambda: False)()  # SEP-2549: TTL ran out
            if not notified and not expired:
                continue
            c.tools_changed.clear()
            if not notified:
                agent.stats["mcp_ttl_relists"] = agent.stats.get("mcp_ttl_relists", 0) + 1
            try:
                added, removed, changed = refresh_client(agent, c, agent.config, self.warnings)
            except Exception as e:  # noqa: BLE001  a failed re-list keeps the old tools
                agent.stats["mcp_refresh_errors"] = agent.stats.get("mcp_refresh_errors", 0) + 1
                self.notes.append(f"[harness] MCP server {c.name} said its tools changed, but re-listing failed "
                                  f"({type(e).__name__}); its earlier tools are kept.")
                continue
            agent.stats["mcp_refreshes"] = agent.stats.get("mcp_refreshes", 0) + 1
            parts = []
            if added:
                parts.append("added " + ", ".join(added) + (" (find them with search_tools)" if agent.has_catalog else ""))
            if removed:
                kept = [n for n in removed if getattr(agent.registry.get(n), "masked", False)]
                gone = [n for n in removed if n not in kept]
                if gone:
                    parts.append("removed " + ", ".join(gone))
                if kept:
                    parts.append("removed " + ", ".join(kept) + " (still listed so the prompt cache holds, "
                                 "but calls to " + ("them" if len(kept) > 1 else "it") + " now fail)")
            if changed:
                parts.append("updated " + ", ".join(changed))
            if parts:
                self.notes.append(f"[harness] MCP server {c.name} changed its tools: " + "; ".join(parts) + ".")

    def tail_notes(self, agent) -> list[str]:
        out, self.notes = self.notes, []
        return out
