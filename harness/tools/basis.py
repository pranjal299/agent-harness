"""A write is checked against what it was based on (`write_basis_check`, tools round 112).

From the ideas log part 4: CommitGuard (arXiv 2607.10487) rechecks, at each durable write, that the evidence the
write rests on is still fresh and about the same target; unguarded, 207 of 216 runs whose evidence had changed
still committed, while 262 of 270 looked successful. Verdict staleness (2608.26306) found the same for approvals.
In a tool layer the common case is read-then-write on an external service: the agent reads order 7, decides,
and updates order 7, while someone else changed order 7 in between. The write then acts on a state that no
longer holds, and nothing in the run shows it. File edits already have this check (an edit is refused when the
file changed since it was read); external tools had none.

Flag `write_basis_check` (default on). For an external tool (MCP or catalog) that is not read-only, the basis is
the most recent successful call of a read-only tool of the same server whose arguments are not empty and all
appear, with the same values, in the write's arguments (get_order {"id": 7} for update_order {"id": 7, ...}).
Right before the write, that read is made again; if its result differs from the first time (volatile keys such
as timestamps and request ids ignored), the write is not made and the call returns an error naming what changed.
The new result becomes the basis, so the model can re-read, decide, and write again. No basis, no extra call.
Reads that list everything (no arguments) are never a basis, since any change anywhere would stop every write.
Only tools whose read-only flag counts (trusted servers) are re-read.

After a write goes through, the bases it matched are dropped: the write itself changed them, and a second write
should not be stopped by the first one's own change. Bases are not kept across a resume (a resumed run starts
with none, so it checks nothing until it reads again). Stats: basis_rechecks, basis_changed.
Bench: harness/tools/bench/write_basis.py.
"""
from __future__ import annotations

import json

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError, registry_unchanged

FLAG = register_flag("write_basis_check", "Before a write to an external tool, re-read the record it was based on "
                     "(the latest read-only call of the same server with matching arguments); if it changed since "
                     "the agent read it, the write is not made and the change is named", area="tools")
VOLATILE = {"fetched_at", "retrieved_at", "server_time", "generated_at", "now", "request_id", "trace_id",
            "requestid", "traceid", "took_ms", "elapsed_ms", "latency_ms", "cache", "cached"}
MAX_BASES = 200


def server_of(t) -> str:
    """The service a tool belongs to: its MCP client, else its namespace (crm_get_contact -> crm). '' = unknown,
    and a tool with no known service is never paired."""
    client = getattr(t, "mcp_client", None)
    if client is not None:
        return f"mcp:{id(client)}"
    from .search import namespace_of
    return namespace_of(t)


def _norm(value):
    if isinstance(value, dict):
        return {k: _norm(v) for k, v in sorted(value.items()) if str(k).lower() not in VOLATILE}
    if isinstance(value, list):
        return [_norm(v) for v in value]
    return value


def normalized(out) -> object:
    s = str(out).strip()
    try:
        return _norm(json.loads(s))
    except ValueError:
        return s


def diff(a, b, path: str = "", out: list[str] | None = None) -> list[str]:
    out = [] if out is None else out
    if len(out) >= 4:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if a.get(k) != b.get(k):
                diff(a.get(k), b.get(k), f"{path}.{k}" if path else str(k), out)
        return out
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                diff(x, y, f"{path}[{i}]", out)
        return out
    show = lambda v: json.dumps(v)[:40] if not isinstance(v, str) else repr(v[:40])  # noqa: E731
    out.append(f"{path or 'the result'}: {show(a)} -> {show(b)}")
    return out


def matches(read_args: dict, write_args: dict) -> bool:
    return bool(read_args) and all(k in write_args and write_args[k] == v for k, v in read_args.items())


@register(FLAG)
class WriteBasis(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.bases: list[dict] = []  # newest last: {server, tool, args, result, step}

    def _external(self, agent, t) -> bool:
        return bool(getattr(t, "external", False) or getattr(t, "mcp_client", None) is not None
                    or any(c is t for c in getattr(agent, "catalog", ())))

    def on_start(self, agent) -> None:
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)
        return None

    def _wrap_all(self, agent) -> None:
        if registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_basis_owner", None) is self or not self._external(agent, t):
                continue
            t._basis_owner = self
            t.fn = (self._wrap_read if t.read_only else self._wrap_write)(t, t.fn, agent)

    def _wrap_read(self, tool, orig, agent):
        def fn(ctx, args):
            out = orig(ctx, args)
            if isinstance(out, str) and isinstance(args, dict) and args and server_of(tool):
                self.bases = [b for b in self.bases if not (b["tool"] == tool.name and b["args"] == args)]
                self.bases.append({"server": server_of(tool), "tool": tool.name, "args": dict(args),
                                   "result": normalized(out), "step": agent.step, "fn": orig})
                del self.bases[:-MAX_BASES]
            return out
        fn.__wrapped__ = orig
        return fn

    def _wrap_write(self, tool, orig, agent):
        def fn(ctx, args):
            if isinstance(args, dict):
                srv = server_of(tool)
                base = next((b for b in reversed(self.bases) if b["server"] == srv and matches(b["args"], args)), None)
                if base is not None:
                    self._recheck(agent, ctx, tool.name, base)
                out = orig(ctx, args)
                self.bases = [b for b in self.bases if not (b["server"] == srv and matches(b["args"], args))]
                return out
            return orig(ctx, args)
        fn.__wrapped__ = orig
        return fn

    def _recheck(self, agent, ctx, name: str, base: dict) -> None:
        agent.stats["basis_rechecks"] = agent.stats.get("basis_rechecks", 0) + 1
        try:
            now = base["fn"](ctx, dict(base["args"]))
        except ToolError as e:  # the server's text is left out: this error is outside the untrusted-data fence
            agent.stats["basis_changed"] = agent.stats.get("basis_changed", 0) + 1
            raise ToolError(f"{name} was not run: re-reading what it is based on ({base['tool']} "
                            f"{json.dumps(base['args'])}) now returns an error, so it may be gone or changed.",
                            f"Call {base['tool']} again to see what happened before writing.") from e
        new = normalized(now)
        if new == base["result"]:
            return
        changes = diff(base["result"], new)
        base["result"], base["step"] = new, agent.step
        agent.stats["basis_changed"] = agent.stats.get("basis_changed", 0) + 1
        raise ToolError(f"{name} was not run: what it is based on changed since you read it ({base['tool']} "
                        f"{json.dumps(base['args'])}: {'; '.join(changes)}).",
                        f"Read {base['tool']} again, decide whether the write still makes sense, then write again. "
                        "Nothing was sent.")
