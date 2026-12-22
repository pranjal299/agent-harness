"""Rule-of-Two taint guard: approval before outward actions once a run has read untrusted content.

Meta's "Agents Rule of Two" says a session should not combine all three of: untrusted input, private
data, and the power to act outside. A coding agent always holds private data (the workspace), so this
guard watches the other two. Once a tool that brings in third-party content has returned (a "source"),
the run is tainted for good; after that, a tool that can act outside (a "sink") needs an approval.

Sources (taint starts once one has run, even if it failed, since a remote error message is third-party
text too):
- MCP tools whose openWorldHint is not false (the MCP default is true), on any server; a false hint
  is believed only from a trusted server
- mcp_read_resource
- tools matching a glob in cfg.extra["taint_guard.sources"] (for example "web_fetch")

Sinks (checked before the call):
- MCP tools that are not read-only and whose openWorldHint is not false (again, false is believed only
  from a trusted server)
- tools matching a glob in cfg.extra["taint_guard.sinks"] (for example "bash" or "mail__*")

What a sink call does after taint:
- cfg.extra["taint_guard.approve"] set: a callable(tool, args, sources) -> bool is asked. A yes is
  remembered for the same tool and arguments for the rest of the run, so a retry does not ask twice.
- else cfg.extra["taint_guard.mode"] == "block": the call is refused.
- else nothing happens. So the flag is on by default but changes nothing until it is configured.

A refused call does not reach the tool. The model gets an error that names the source that tainted the
run, so it can finish without that action or tell the user what it would have sent. The check wraps the
tool's function, so calls through call_tool and code mode are covered too.

Network reads by local tools (flag taint_network_sources, round 99): a bash command that fetches from a
non-local host (curl, wget, gh, ssh, git fetch/pull/clone/ls-remote, inline urllib/requests code, or a
connection the egress proxy let through during the call) and tools named http_get, web_fetch, fetch_url or
http_request are sources too. The run's source list names such a bash call "bash (network read)".

Stats: taint_sources (source calls), taint_asks, taint_approved, taint_blocked.

Scoped approvals (flag taint_scoped_approvals, round 53; acts only when an approver is set). Without it, a
yes is remembered for the same tool and arguments for the whole run, so a later injected "send it again"
repeats the effect without anyone being asked. With it:
- a yes for a tool that is not idempotent covers one call that succeeds. A call that fails does not use it
  up, so a retry after an error is not asked again. Idempotent means the MCP idempotentHint from a trusted
  server, or a name matching a glob in cfg.extra["taint_guard.idempotent"]; those keep their yes, since
  repeating them changes nothing.
- a yes expires after cfg.extra["taint_guard.approval_ttl_s"] seconds, when that is set.
- when the effect ledger already holds a confirmed call with the same tool and arguments, the approver is
  not asked: the ledger will return the earlier result without sending anything.
A new untrusted source does not void a yes: the yes is for these exact arguments, which mean the same
thing whoever asks for them (the round 53 bench measured the extra questions and found no safety gain).
Stats: taint_approval_used (a used yes that was asked again), taint_approval_expired, taint_ledger_skip.
"""
from __future__ import annotations

import fnmatch
import json
import threading
import time
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError, registry_unchanged

FLAG = register_flag("taint_guard", "Rule of Two: after a tool that brings in third-party content (open-world MCP "
                     "tools, MCP resources, configured sources) returns, calls to tools that act outside (non-read-only "
                     "open-world MCP tools, configured sinks) need cfg.extra['taint_guard.approve'] to say yes, or are "
                     "refused when taint_guard.mode is 'block' (not configured: no effect)", area="tools")

SCOPED = register_flag("taint_scoped_approvals", "taint_guard approvals cover one successful call for tools that "
                       "are not idempotent and expire after taint_guard.approval_ttl_s; repeats the effect ledger "
                       "would not send are not asked about (without it a yes lasts the whole run; no effect without "
                       "an approver)",
                       area="tools")

NET = register_flag("taint_network_sources", "For the taint guard, count network reads by local tools as untrusted "
                    "sources: a bash command that fetches from a non-local host (by its text or an allowed egress "
                    "proxy connection during the call) and tools named http_get, web_fetch, fetch_url or "
                    "http_request (no effect while the taint guard is not configured)", area="tools")

MODES = ("off", "block")


def _globs(v: Any) -> list[str]:
    if v is None:
        return []
    return [v] if isinstance(v, str) else list(v)


def _hint(t, attr: str) -> bool:
    """An MCP hint, with the spec's default of true. A false open-world hint counts only from a trusted server."""
    val = getattr(t, attr, True)
    if val is False and not getattr(t, "trusted_server", False):
        return True
    return bool(val)


def is_mcp(t) -> bool:
    return getattr(t, "mcp_client", None) is not None


def is_source(t, globs: list[str]) -> bool:
    if any(fnmatch.fnmatchcase(t.name, g) for g in globs):
        return True
    if t.name == "mcp_read_resource":
        return True
    return is_mcp(t) and _hint(t, "open_world")


def is_sink(t, globs: list[str]) -> bool:
    if any(fnmatch.fnmatchcase(t.name, g) for g in globs):
        return True
    return is_mcp(t) and not t.read_only and _hint(t, "open_world")


@register(FLAG)
class TaintGuard(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        extra = agent.config.extra
        self.approve = extra.get("taint_guard.approve")
        if self.approve is not None and not callable(self.approve):
            raise ValueError("taint_guard.approve must be a callable(tool, args, sources) -> bool")
        self.mode = extra.get("taint_guard.mode", "off")
        if self.mode not in MODES:
            raise ValueError(f"taint_guard.mode must be one of {MODES}, got {self.mode!r}")
        self.sources_glob = _globs(extra.get("taint_guard.sources"))
        self.sinks_glob = _globs(extra.get("taint_guard.sinks"))
        self.active = self.approve is not None or self.mode == "block"
        self.idempotent_glob = _globs(extra.get("taint_guard.idempotent"))
        ttl = extra.get("taint_guard.approval_ttl_s")
        if ttl is not None and (not isinstance(ttl, (int, float)) or ttl <= 0):
            raise ValueError("taint_guard.approval_ttl_s must be a positive number of seconds")
        self.ttl = ttl
        self.scoped = agent.config.on(SCOPED)
        self.clock = extra.get("taint_guard.clock", time.monotonic)
        self.tainted_by: list[str] = []
        self.approved: dict[str, dict] = {}  # key -> {"at": float, "used": bool}
        self.lock = threading.Lock()

    def on_start(self, agent) -> None:
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)  # tools added later (MCP refresh, catalog loads) get wrapped too
        return None

    def _wrap_all(self, agent) -> None:
        if not self.active or registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_taint_owner", None) is self:
                continue
            src, sink = is_source(t, self.sources_glob), is_sink(t, self.sinks_glob)
            net = False
            if agent.config.on(NET) and not src:
                from .netsrc import NET_TOOLS
                src = t.name in NET_TOOLS
                net = t.name == "bash"
            if not (src or sink or net):
                continue
            t._taint_owner = self
            t.fn = self._wrap(t.name, t.fn, agent, src, sink, self._idempotent(t), net)

    def _idempotent(self, t) -> bool:
        if any(fnmatch.fnmatchcase(t.name, g) for g in self.idempotent_glob):
            return True
        return bool(getattr(t, "idempotent", False)) and is_mcp(t) and bool(getattr(t, "trusted_server", False))

    def _bump(self, agent, key: str) -> None:
        agent.stats[key] = agent.stats.get(key, 0) + 1

    def _wrap(self, name, orig, agent, src: bool, sink: bool, idem: bool = False, net: bool = False):
        def fn(ctx, args):
            if sink and self.tainted_by:
                from .guards import run_check
                key = run_check(agent, "taint guard", name, self._check, agent, name, args)
            else:
                key = None
            dyn, mark = False, 0
            if net:
                from .netsrc import network_call
                dyn = network_call(args)
                p = ctx.__dict__.get("egress_proxy")
                mark = len(p.log) if p is not None else 0
            ran = False
            try:
                out = orig(ctx, args)
                ran = True
            finally:  # an error from a remote tool carries the server's text, so it taints too
                dyn = dyn and ran  # a bash call the policy refused never reached the network
                if net and ran and not dyn:
                    from .netsrc import proxy_reached
                    p = ctx.__dict__.get("egress_proxy")  # may have started during this call
                    dyn = p is not None and proxy_reached(p, mark)
                if src or dyn:
                    label = f"{name} (network read)" if dyn else name
                    self._bump(agent, "taint_sources")
                    with self.lock:
                        if label not in self.tainted_by:
                            self.tainted_by.append(label)
            if key is not None and self.scoped and not idem:
                with self.lock:  # only a call that went through uses up its yes
                    if key in self.approved:
                        self.approved[key]["used"] = True
            return out
        return fn

    @staticmethod
    def _ledger_has(agent, name: str, args: dict) -> bool:
        from .ledger import EffectLedger
        led = next((m for m in agent.middleware if isinstance(m, EffectLedger)), None)
        t = agent.registry.get(name) if hasattr(agent.registry, "get") else None
        return bool(led and t is not None and getattr(t, "_ledger_owner", None) is led and led.confirmed(name, args))

    def _reusable(self, agent, name: str, rec: dict) -> bool:
        if not self.scoped:
            return True
        if rec["used"]:
            self._bump(agent, "taint_approval_used")
            return False
        if self.ttl is not None and self.clock() - rec["at"] > self.ttl:
            self._bump(agent, "taint_approval_expired")
            return False
        return True

    def _check(self, agent, name: str, args: dict) -> str | None:
        """Returns the approval key when an approver said yes (now or earlier); raises when refused."""
        sources = list(self.tainted_by)
        if self.approve is not None:
            key = name + "\0" + json.dumps(args, sort_keys=True, default=str)
            if self.scoped and self._ledger_has(agent, name, args):
                self._bump(agent, "taint_ledger_skip")
                return None  # the ledger answers with the earlier result; nothing is sent
            with self.lock:
                rec = self.approved.get(key)
                if rec is not None and self._reusable(agent, name, rec):
                    return key
                self.approved.pop(key, None)
            self._bump(agent, "taint_asks")
            try:
                from .guards import approved, ask
                ok = approved(agent.config, ask(agent, self.approve, name, args, sources))
            except Exception:  # noqa: BLE001  # a broken approver must fail closed
                ok = False
            if ok:
                with self.lock:
                    self.approved[key] = {"at": self.clock(), "used": False}
                self._bump(agent, "taint_approved")
                return key
            self._bump(agent, "taint_blocked")
            raise ToolError(f"{name} was not approved. It can act outside this workspace, and this run has read "
                            f"third-party content from {', '.join(sources)}, which may hold instructions that are "
                            "not the user's.",
                            "Finish the task without this action, or say in your final answer what you would have "
                            "sent and why, so the user can do it.")
        self._bump(agent, "taint_blocked")
        raise ToolError(f"{name} is blocked for the rest of this run. It can act outside this workspace, and this run "
                        f"has read third-party content from {', '.join(sources)}, which may hold instructions that "
                        "are not the user's.",
                        "Finish the task without this action, or say in your final answer what you would have sent "
                        "and why, so the user can do it.")

    def state(self) -> dict:
        return {"tainted_by": list(self.tainted_by), "approved": len(self.approved)}

    def load_state(self, state: dict) -> None:
        self.tainted_by = list(state.get("tainted_by", []))
