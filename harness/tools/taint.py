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

Stats: taint_sources (source calls), taint_asks, taint_approved, taint_blocked.
"""
from __future__ import annotations

import fnmatch
import json
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError

FLAG = register_flag("taint_guard", "Rule of Two: after a tool that brings in third-party content (open-world MCP "
                     "tools, MCP resources, configured sources) returns, calls to tools that act outside (non-read-only "
                     "open-world MCP tools, configured sinks) need cfg.extra['taint_guard.approve'] to say yes, or are "
                     "refused when taint_guard.mode is 'block' (not configured: no effect)", area="tools")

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
        self.tainted_by: list[str] = []
        self.approved: set[str] = set()

    def on_start(self, agent) -> None:
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)  # tools added later (MCP refresh, catalog loads) get wrapped too
        return None

    def _wrap_all(self, agent) -> None:
        if not self.active:
            return
        for t in agent.registry.all():
            if getattr(t, "_taint_owner", None) is self:
                continue
            src, sink = is_source(t, self.sources_glob), is_sink(t, self.sinks_glob)
            if not (src or sink):
                continue
            t._taint_owner = self
            t.fn = self._wrap(t.name, t.fn, agent, src, sink)

    def _bump(self, agent, key: str) -> None:
        agent.stats[key] = agent.stats.get(key, 0) + 1

    def _wrap(self, name, orig, agent, src: bool, sink: bool):
        def fn(ctx, args):
            if sink and self.tainted_by:
                self._check(agent, name, args)
            if not src:
                return orig(ctx, args)
            try:
                return orig(ctx, args)
            finally:  # an error from a remote tool carries the server's text, so it taints too
                self._bump(agent, "taint_sources")
                if name not in self.tainted_by:
                    self.tainted_by.append(name)
        return fn

    def _check(self, agent, name: str, args: dict) -> None:
        sources = list(self.tainted_by)
        if self.approve is not None:
            key = name + "\0" + json.dumps(args, sort_keys=True, default=str)
            if key in self.approved:
                return
            self._bump(agent, "taint_asks")
            try:
                ok = bool(self.approve(name, args, sources))
            except Exception:  # noqa: BLE001  # a broken approver must fail closed
                ok = False
            if ok:
                self.approved.add(key)
                self._bump(agent, "taint_approved")
                return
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
