"""MCP Events extension (SEP-3415, io.modelcontextprotocol/events), poll delivery (tools round 41).

Without events, an agent that waits for something outside it (a CI run, a deploy, an email) calls a status
tool again and again: each check is a model turn and a tool call, and most come back "still running". A
server that declares the extension lets the client subscribe once and read only what happened.

With the flag on, and only when a loaded server declares the extension, the agent gets:

    mcp_list_events()                         the event types each server offers (events/list)
    mcp_watch_event(server, name, arguments)  subscribe; starts "from now" (poll with a null cursor)
    mcp_wait_events(timeout_s, names)         block until a watched event arrives or the timeout ends,
                                              then return the new events

What the client side does, following the spec:
- Every events/poll carries the client capability in `_meta` (io.modelcontextprotocol/clientCapabilities
  -> extensions -> io.modelcontextprotocol/events), as the extension asks.
- Polls follow the server: again at once while hasMore, otherwise after nextPollMs, with a floor
  (cfg.extra["mcp_events.min_poll_ms"], default 1000, the spec's floor).
- Events are de-duplicated by eventId within a subscription (name plus canonical arguments), since
  delivery is at least once.
- truncated: true means events may have been lost; the result says so and asks the model to re-read the
  state with tools rather than trust the list as complete.
- A null response cursor means the server cannot replay: that cursor is never persisted. A saved cursor is
  resumed with maxAgeMs (cfg.extra["mcp_events.max_age_ms"], default 300000) so a stale cursor does not
  replay a flood.
- NotFound (-32023), Forbidden (-32024), Unsupported (-32026) and method-not-found (-32601) end the
  subscription and say why; ResourceExhausted (-32025) and a lost connection back off and keep it.
- Payloads are third-party data: the tools are external, so result_shaping fences them. Between turns the
  harness polls due subscriptions and adds only a count ("2 new events waiting ..."), never payload text.
- Each wait returns at most 20 events and 2,000 characters of data per event; the rest stay queued.
- Subscriptions, cursors, recent eventIds and queued events are saved in middleware state, so a resumed
  run picks up where it left off without duplicates.

Stats: mcp_event_types, mcp_event_watches, mcp_event_polls, mcp_events_delivered, mcp_event_dupes_dropped,
mcp_event_gaps, mcp_event_waits, mcp_event_subs_ended.
"""
from __future__ import annotations

import json
import time
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from ..types import ToolSchema
from .base import Tool, ToolContext, ToolError
from .mcp import MCPError

FLAG = register_flag("mcp_events", "Subscribe to MCP server events (SEP-3415, poll delivery): watch an event type "
                     "once and wait for it instead of polling a status tool every turn; dedup by eventId, warn on "
                     "gaps, resume cursors, fence payloads", area="tools")

EXT = "io.modelcontextprotocol/events"
META = {"io.modelcontextprotocol/clientCapabilities": {"extensions": {EXT: {}}}}
FATAL = {-32023: "the server does not know this event", -32024: "the server refused this subscription",
         -32026: "the server does not support this event or delivery", -32601: "the server does not offer events/poll"}
EXHAUSTED = -32025
MAX_RETURN = 20
MAX_DATA = 2000
SEEN_KEEP = 500
PAGES = 10


def has_events(client) -> bool:
    caps = getattr(client, "server_capabilities", None) or {}
    return EXT in (caps.get("extensions") or {})


def list_events(client, max_pages: int = 20) -> list[dict]:
    out, cursor = [], None
    for _ in range(max_pages):
        params: dict[str, Any] = {"_meta": META}
        if cursor:
            params["cursor"] = cursor
        res = client.request("events/list", params)
        out.extend(e for e in (res.get("events") or []) if isinstance(e, dict) and e.get("name"))
        cursor = res.get("nextCursor")
        if not cursor:
            break
    return out


def poll_events(client, name: str, arguments: dict, cursor: str | None, max_age_ms: int | None = None,
                max_events: int | None = None) -> dict:
    params: dict[str, Any] = {"name": name, "arguments": arguments, "cursor": cursor, "_meta": META}
    if max_age_ms is not None and cursor is not None:
        params["maxAgeMs"] = int(max_age_ms)
    if max_events:
        params["maxEvents"] = int(max_events)
    res = client.request("events/poll", params)
    if not isinstance(res, dict):
        raise MCPError("events/poll returned no result")
    return res


def sub_key(server: str, name: str, arguments: dict) -> str:
    return f"{server}\x1f{name}\x1f{json.dumps(arguments or {}, sort_keys=True, separators=(',', ':'))}"


def _clients(agent) -> dict[str, Any]:
    out = {}
    for t in agent.registry.all():
        c = getattr(t, "mcp_client", None)
        if c is not None and has_events(c):
            out[c.name] = c
    return out


def _short(data: Any) -> Any:
    text = json.dumps(data, ensure_ascii=False, default=str)
    if len(text) <= MAX_DATA:
        return data
    return text[:MAX_DATA] + f"... [{len(text) - MAX_DATA} more characters cut]"


@register(FLAG)
class McpEvents(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.subs: dict[str, dict] = {}
        self.types: dict[str, list[dict]] = {}
        self.ended: list[str] = []
        self.announced = 0
        self.notes: list[str] = []
        self.counts: dict[str, int] = {}
        self.sleep = time.sleep
        self.clock = time.monotonic

    # ---- settings and bookkeeping
    def _x(self, key: str, default):
        return self.agent.config.extra.get(f"mcp_events.{key}", default)

    def _count(self, key: str, n: int = 1) -> None:
        stats = getattr(self.agent, "stats", None)
        if isinstance(stats, dict):
            stats[key] = stats.get(key, 0) + n
        else:
            self.counts[key] = self.counts.get(key, 0) + n

    def _client(self, server: str):
        c = _clients(self.agent).get(server)
        if c is None:
            names = ", ".join(sorted(_clients(self.agent))) or "none"
            raise ToolError(f"No MCP server named {server!r} offers events. Servers with events: {names}.")
        return c

    # ---- polling
    def _poll_sub(self, sub: dict) -> int:
        """Poll one subscription until it has no more pages; queue new events. Returns how many were new."""
        c = _clients(self.agent).get(sub["server"])
        if c is None:
            return 0
        seen = sub.setdefault("seen", [])
        seen_set = set(seen)
        new = 0
        floor = max(0, int(self._x("min_poll_ms", 1000))) / 1000
        for _ in range(PAGES):
            self._count("mcp_event_polls")
            try:
                res = poll_events(c, sub["name"], sub["args"], sub.get("cursor"),
                                  max_age_ms=self._x("max_age_ms", 300000), max_events=50)
            except MCPError as ex:
                if ex.code in FATAL:
                    self._end(sub, f"{FATAL[ex.code]} ({ex})")
                else:
                    back = 30.0 if ex.code == EXHAUSTED else min(600.0, max(floor, 2 * sub.get("backoff", floor / 2 or 1)))
                    sub["backoff"] = back
                    sub["due"] = self.clock() + back
                return new
            sub.pop("backoff", None)
            if res.get("truncated"):
                sub["gap"] = True
                self._count("mcp_event_gaps")
            for e in res.get("events") or []:
                if not isinstance(e, dict):
                    continue
                eid = str(e.get("eventId", ""))
                if eid and eid in seen_set:
                    self._count("mcp_event_dupes_dropped")
                    continue
                if eid:
                    seen.append(eid)
                    seen_set.add(eid)
                sub.setdefault("pending", []).append({"server": sub["server"], "name": e.get("name", sub["name"]),
                                                      "eventId": eid, "timestamp": e.get("timestamp"),
                                                      "data": e.get("data")})
                new += 1
            del seen[:max(0, len(seen) - SEEN_KEEP)]
            cur = res.get("cursor")
            sub["no_replay"] = cur is None
            sub["cursor"] = cur
            if not res.get("hasMore"):
                nxt = res.get("nextPollMs")
                wait = max(floor, (nxt / 1000) if isinstance(nxt, (int, float)) and not isinstance(nxt, bool) else floor)
                sub["due"] = self.clock() + wait
                break
        return new

    def _end(self, sub: dict, why: str) -> None:
        key = sub_key(sub["server"], sub["name"], sub["args"])
        if key in self.subs:
            del self.subs[key]
            self._count("mcp_event_subs_ended")
            self.ended.append(f"Stopped watching {sub['name']} on {sub['server']}: {why}.")

    def _poll_due(self) -> int:
        now, new = self.clock(), 0
        for sub in list(self.subs.values()):
            if sub.get("due", 0) <= now:
                new += self._poll_sub(sub)
        return new

    def _pending(self, names: set[str] | None) -> list[dict]:
        out = []
        for sub in self.subs.values():
            if names and sub["name"] not in names:
                continue
            out.extend(sub.get("pending") or [])
        return out

    # ---- tool bodies
    def list_types(self) -> str:
        lines = []
        for server, c in sorted(_clients(self.agent).items()):
            try:
                types = list_events(c)
            except MCPError as ex:
                lines.append(f"{server}: could not list events ({ex})")
                continue
            self.types[server] = types
            self._count("mcp_event_types", len(types))
            for t in types:
                delivery = t.get("delivery") or []
                note = "" if "poll" in delivery or not delivery else " (no poll delivery; cannot be watched here)"
                args = ", ".join(sorted(((t.get("inputSchema") or {}).get("properties") or {}).keys()))
                lines.append(f"{server}: {t['name']} - {str(t.get('description', ''))[:200]}"
                             + (f" [arguments: {args}]" if args else "") + note)
        return "\n".join(lines) or "No event types offered."

    def watch(self, server: str, name: str, arguments: Any) -> str:
        c = self._client(server)
        if arguments in (None, ""):
            arguments = {}
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except ValueError:
                raise ToolError("arguments must be a JSON object") from None
        if not isinstance(arguments, dict):
            raise ToolError("arguments must be a JSON object")
        types = self.types.get(server)
        if types is None:
            try:
                types = self.types[server] = list_events(c)
            except MCPError:
                types = None
        if types is not None:
            t = next((t for t in types if t.get("name") == name), None)
            if t is None:
                raise ToolError(f"{server} offers no event named {name!r}. Offered: "
                                + (", ".join(t["name"] for t in types) or "none"))
            if "poll" not in (t.get("delivery") or ["poll"]):
                raise ToolError(f"{name} on {server} is not delivered by polling, so it cannot be watched here.")
        key = sub_key(server, name, arguments)
        if key in self.subs:
            return f"Already watching {name} on {server}."
        sub = {"server": server, "name": name, "args": arguments, "cursor": None, "seen": [], "pending": [], "due": 0}
        self.subs[key] = sub
        self._poll_sub(sub)  # a null cursor starts "from now" and returns the cursor to continue from
        if key not in self.subs:
            raise ToolError(self.ended[-1])
        self._count("mcp_event_watches")
        return (f"Watching {name} on {server}" + (f" with {json.dumps(arguments)}" if arguments else "")
                + ". New events come back from mcp_wait_events; use it instead of checking a status tool repeatedly.")

    def wait(self, timeout_s: Any, names: Any) -> str:
        if not self.subs:
            raise ToolError("Nothing is being watched. Use mcp_watch_event first.")
        cap = float(self._x("max_wait_s", 60))
        try:
            timeout = max(0.0, min(cap, float(timeout_s if timeout_s not in (None, "") else 30)))
        except (TypeError, ValueError):
            raise ToolError("timeout_s must be a number of seconds") from None
        if isinstance(names, str):
            names = [n.strip() for n in names.split(",") if n.strip()]
        scope = set(names) if names else None
        if scope and not any(s["name"] in scope for s in self.subs.values()):
            raise ToolError("None of those event names is being watched: " + ", ".join(sorted(scope)))
        self._count("mcp_event_waits")
        deadline = self.clock() + timeout
        while True:
            self._poll_due()
            got = self._pending(scope)
            if got or not self.subs or self.clock() >= deadline:
                break
            nxt = min((s.get("due", 0) for s in self.subs.values()), default=deadline)
            self.sleep(max(0.01, min(deadline, nxt) - self.clock()))
        return self._deliver(scope, timeout)

    def _deliver(self, scope: set[str] | None, timeout: float) -> str:
        out, gap, left = [], [], 0
        for sub in self.subs.values():
            if scope and sub["name"] not in scope:
                continue
            pend = sub.get("pending") or []
            take = pend[:max(0, MAX_RETURN - len(out))]
            sub["pending"] = pend[len(take):]
            left += len(sub["pending"])
            out.extend(take)
            if sub.pop("gap", False):
                gap.append(f"{sub['name']} on {sub['server']}")
        self.announced = sum(len(s.get("pending") or []) for s in self.subs.values())
        self._count("mcp_events_delivered", len(out))
        lines = [json.dumps({**e, "data": _short(e.get("data"))}, ensure_ascii=False, default=str) for e in out]
        head = (f"{len(out)} new event(s):" if out else f"No new events in {timeout:g}s.")
        tail = []
        if left:
            tail.append(f"{left} more event(s) are queued; call mcp_wait_events again to read them.")
        if gap:
            tail.append("Some events may have been missed for " + ", ".join(gap) + " (the server's buffer was cut "
                        "off). Re-read the current state with tools before relying on this list as complete.")
        tail.extend(self.ended)
        self.ended.clear()
        if not out:
            watched = ", ".join(sorted(f"{s['name']} on {s['server']}" for s in self.subs.values())) or "nothing"
            tail.append(f"Still watching: {watched}.")
        return "\n".join([head, *lines, *tail])

    # ---- hooks
    def tools(self, agent) -> list:
        if not _clients(agent):
            return []
        mw = self

        def list_tool(ctx: ToolContext, args: dict[str, Any]) -> str:
            return mw.list_types()

        def watch_tool(ctx: ToolContext, args: dict[str, Any]) -> str:
            return mw.watch(str(args.get("server", "")), str(args.get("name", "")), args.get("arguments"))

        def wait_tool(ctx: ToolContext, args: dict[str, Any]) -> str:
            return mw.wait(args.get("timeout_s"), args.get("names"))

        servers = ", ".join(sorted(_clients(agent)))
        tools = [
            Tool(ToolSchema("mcp_list_events", f"List the event types MCP servers offer ({servers}).",
                            {"type": "object", "properties": {}}), list_tool, read_only=True),
            Tool(ToolSchema("mcp_watch_event", "Subscribe to an MCP server event (for example a CI run finishing) "
                            "so you can wait for it instead of checking a status tool every turn. Starts from now.",
                            {"type": "object", "properties": {"server": {"type": "string"}, "name": {"type": "string"},
                                                              "arguments": {"type": "object"}},
                             "required": ["server", "name"]}), watch_tool, read_only=True),
            Tool(ToolSchema("mcp_wait_events", "Wait until a watched event arrives (or timeout_s passes) and return "
                            "the new events. Optional names limits it to some event names.",
                            {"type": "object", "properties": {"timeout_s": {"type": "number"},
                                                              "names": {"type": "array", "items": {"type": "string"}}}}),
                 wait_tool, read_only=True),
        ]
        for t in tools:
            t.external = True  # type: ignore[attr-defined]  # payloads are third-party data
        return tools

    def on_start(self, agent) -> None:
        for k, v in self.counts.items():
            agent.stats[k] = agent.stats.get(k, 0) + v
        self.counts.clear()

    def before_turn(self, agent) -> None:
        if not self.subs or not self._x("poll_each_turn", True):
            return
        self._poll_due()
        waiting = sum(len(s.get("pending") or []) for s in self.subs.values())
        if waiting > self.announced:
            names = sorted({s["name"] for s in self.subs.values() if s.get("pending")})
            self.notes.append(f"{waiting} new MCP event(s) waiting ({', '.join(names)}). Read them with mcp_wait_events.")
            self.announced = waiting
        if self.ended:
            self.notes.extend(self.ended)
            self.ended.clear()

    def tail_notes(self, agent) -> list[str]:
        out, self.notes = self.notes, []
        return out

    def state(self) -> dict[str, Any]:
        subs = []
        for s in self.subs.values():
            subs.append({"server": s["server"], "name": s["name"], "args": s["args"],
                         "cursor": None if s.get("no_replay") else s.get("cursor"),
                         "seen": (s.get("seen") or [])[-200:], "pending": (s.get("pending") or [])[:100]})
        return {"subs": subs}

    def load_state(self, data: dict[str, Any]) -> None:
        for s in data.get("subs", []) or []:
            if not isinstance(s, dict) or not s.get("server") or not s.get("name"):
                continue
            args = s.get("args") if isinstance(s.get("args"), dict) else {}
            self.subs[sub_key(s["server"], s["name"], args)] = {
                "server": s["server"], "name": s["name"], "args": args, "cursor": s.get("cursor"),
                "seen": [str(x) for x in s.get("seen") or []], "pending": list(s.get("pending") or []), "due": 0}
