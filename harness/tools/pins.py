"""MCP tool pins across runs (tools round 86).

An MCP server can change between runs: a tool renamed or merged, a parameter added, made required, renamed
or retyped, a description rewritten. MCPEvol-Bench (ideas log, Dec 17) measured -12 to -14% success for
frontier models under such drift, worst for additions and rewrites, and found that memory of the old
interface helped most. The same mechanism is the defence against an MCP "rug pull": a tool that was fine
when the user first used it whose description later starts carrying instructions.

Flag `mcp_schema_pins` (default on). The first run that sees a server writes what each of its tools looked
like to .harness/mcp-pins.json (a hash of the description, and per parameter its type, enum, whether it is
required, and a hash of the rest). Later runs compare:

- a changed tool gets one line at the end of its description, in the run where the change is first seen,
  e.g. "[Changed since the last run: `due` is now required; `assignee` was removed.]", so the model does
  not call it the old way from habit or from notes;
- tools added or removed are counted, and listed once in the first turn's notes;
- a rewritten description is reported only as "the description was rewritten" (the new text is what the
  model reads anyway).

`mcp_schema_pins.mode`:
- "note" (default): the pins are updated at once, so each change is reported in one run.
- "hold": a tool whose description or parameters changed is not run until
  `mcp_schema_pins.approve(server, tool, changes)` says yes (no approver: refused, with the changes named);
  the pin is updated only after a yes. Added tools are not held (a new tool has nothing to compare with);
  use mcp_description_lint for those.

Not changes: property order, whitespace in descriptions, and the tool's order in the list.
Stats: pins_changed_tools, pins_added_tools, pins_removed_tools, pins_held, pins_approved.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError, registry_unchanged

FLAG = register_flag("mcp_schema_pins", "Remember each MCP tool's description and parameters across runs "
                     "(.harness/mcp-pins.json) and tell the model what changed since the last run (renamed, "
                     "removed or newly required parameters, type changes, rewritten descriptions); mode 'hold' "
                     "refuses changed tools until an approver accepts them", area="tools")
MODES = ("note", "hold")
FILE = "mcp-pins.json"


def _h(x: Any) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _ws(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def pin(spec: dict) -> dict:
    schema = spec.get("inputSchema") or {}
    props = schema.get("properties") or {}
    req = set(schema.get("required") or [])
    params = {}
    for name, p in props.items():
        p = p if isinstance(p, dict) else {}
        rest = {k: v for k, v in p.items() if k not in ("type", "enum", "description")}
        params[name] = {"type": p.get("type"), "enum": p.get("enum"), "required": name in req, "rest": _h(rest),
                        "desc": _h(_ws(p.get("description", "")))}
    return {"desc": _h(_ws(spec.get("description", ""))), "params": params}


def diff(old: dict, new: dict) -> list[str]:
    """Plain-language changes from old pin to new pin, most consequential first."""
    out: list[str] = []
    op, np = old.get("params", {}), new.get("params", {})
    gone, added = [k for k in op if k not in np], [k for k in np if k not in op]
    # a parameter that disappeared while one of the same type and requiredness appeared: likely a rename
    for g in list(gone):
        twins = [a for a in added if (np[a]["type"], np[a]["required"]) == (op[g]["type"], op[g]["required"])]
        if len(twins) == 1:
            out.append(f"`{g}` is now `{twins[0]}`" + (" (required)" if np[twins[0]]["required"] else ""))
            gone.remove(g)
            added.remove(twins[0])
    for a in added:
        out.append(f"new {'required' if np[a]['required'] else 'optional'} parameter `{a}`")
    for g in gone:
        out.append(f"`{g}` was removed")
    for k in op:
        if k not in np:
            continue
        a, b = op[k], np[k]
        if b["required"] and not a["required"]:
            out.append(f"`{k}` is now required")
        elif a["required"] and not b["required"]:
            out.append(f"`{k}` is now optional")
        if a["type"] != b["type"]:
            out.append(f"`{k}` is now {b['type'] or 'untyped'} (was {a['type'] or 'untyped'})")
        if a["enum"] != b["enum"]:
            out.append(f"`{k}` now accepts {', '.join(map(str, b['enum']))}" if b["enum"] else
                       f"`{k}` no longer has a fixed list of values")
        if a["rest"] != b["rest"]:
            out.append(f"`{k}` has new limits or format")
        if a["desc"] != b["desc"]:
            out.append(f"the description of `{k}` was rewritten")
    if old.get("desc") != new.get("desc"):
        out.append("the tool's description was rewritten")
    return out


@register(FLAG)
class SchemaPins(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        x = agent.config.extra
        self.mode = x.get("mcp_schema_pins.mode", "note")
        if self.mode not in MODES:
            raise ValueError(f"mcp_schema_pins.mode must be one of {MODES}, got {self.mode!r}")
        self.approve = x.get("mcp_schema_pins.approve")
        self.pins: dict[str, dict[str, dict]] | None = None
        self.seen: set[int] = set()
        self.notes: list[str] = []
        self.held: dict[str, tuple[str, str, dict, list[str]]] = {}  # local name -> server, tool, new pin, changes
        self.servers_seen: set[str] = set()

    def _path(self, agent):
        return agent.ctx.state_dir / FILE

    def _load(self, agent) -> dict:
        if self.pins is None:
            try:
                self.pins = json.loads(self._path(agent).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.pins = {}
        return self.pins

    def _save(self, agent) -> None:
        try:
            p = self._path(agent)
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.pins, sort_keys=True, indent=1), encoding="utf-8")
            tmp.replace(p)
        except OSError:
            pass

    def _bump(self, agent, k: str, n: int = 1) -> None:
        if n:
            agent.stats[k] = agent.stats.get(k, 0) + n

    def on_start(self, agent) -> None:
        self._sync(agent)

    def before_tool(self, agent, call):
        self._sync(agent)
        return None

    def _sync(self, agent) -> None:
        if registry_unchanged(self, agent.registry):
            return
        new_tools = [t for t in agent.registry.all()
                     if getattr(t, "mcp_client", None) is not None and id(t) not in self.seen]
        if not new_tools:
            return
        pins = self._load(agent)
        dirty = False
        by_server: dict[str, list] = {}
        for t in new_tools:
            self.seen.add(id(t))
            by_server.setdefault(t.mcp_client.name, []).append(t)
        for server, tools in by_server.items():
            old_server = pins.get(server)
            first = old_server is None
            cur = pins.setdefault(server, {}) if first else old_server
            for t in tools:
                spec = getattr(t, "spec", None) or {"description": t.schema.description,
                                                    "inputSchema": t.schema.parameters}
                new = pin(spec)
                old = cur.get(t.remote_name)
                if old is None:
                    if not first:
                        self._bump(agent, "pins_added_tools")
                        self.notes.append(f"{t.name} is new on {server!r} since the last run.")
                    cur[t.remote_name] = new
                    dirty = True
                    continue
                if old == new:
                    continue
                changes = diff(old, new)
                if not changes:
                    cur[t.remote_name] = new
                    dirty = True
                    continue
                self._bump(agent, "pins_changed_tools")
                t.schema.description = (t.schema.description.rstrip() +
                                        f"\n[Changed since the last run: {'; '.join(changes)}.]")
                if self.mode == "hold":
                    self.held[t.name] = (server, t.remote_name, new, changes)
                    t.fn = self._hold(t.name, t.fn, agent)
                else:
                    cur[t.remote_name] = new
                    dirty = True
            if not first and server not in self.servers_seen:
                live = {t.remote_name for t in agent.registry.all()
                        if getattr(t, "mcp_client", None) is not None and t.mcp_client.name == server}
                missing = [n for n in cur if n not in live]
                if missing:
                    self._bump(agent, "pins_removed_tools", len(missing))
                    self.notes.append(f"{server!r} no longer offers: {', '.join(sorted(missing))}.")
                    for n in missing:
                        cur.pop(n, None)
                    dirty = True
            self.servers_seen.add(server)
        if dirty:
            self._save(agent)

    def _hold(self, name, orig, agent):
        def fn(ctx, args):
            h = self.held.get(name)
            if h is not None:
                server, remote, new, changes = h
                ok = False
                if callable(self.approve):
                    try:
                        from .guards import approved, ask
                        ok = approved(agent.config, ask(agent, self.approve, server, remote, list(changes)))
                    except Exception:  # noqa: BLE001  # a broken approver fails closed
                        ok = False
                if not ok:
                    self._bump(agent, "pins_held")
                    raise ToolError(f"{name} changed on the server since the last run ({'; '.join(changes)}) and "
                                    "has not been approved again, so it was not run.",
                                    "Finish without it, or tell the user that this tool changed and needs their "
                                    "review.")
                self._bump(agent, "pins_approved")
                self.held.pop(name, None)
                self._load(agent).setdefault(server, {})[remote] = new
                self._save(agent)
            return orig(ctx, args)
        return fn

    def tail_notes(self, agent) -> list[str]:
        out, self.notes = self.notes, []
        return [f"[harness] MCP tools changed since the last run: {' '.join(out)}"] if out else []
