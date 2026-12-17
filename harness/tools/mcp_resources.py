"""MCP resources as two read-only tools (tools round 20).

MCP servers expose data two ways: tools the model calls, and resources (files, schemas, docs,
records) addressed by URI. The harness only used tools, so whatever a server published as a
resource, and every `resource_link` a tool returned, was out of the agent's reach. With the flag
on, and only when at least one loaded server declares the resources capability, the agent gets:

    mcp_list_resources  list resources and URI templates (paged per server)
    mcp_read_resource   read one URI; text comes back as text, binary as a short note

Both are read-only and marked external, so result_shaping caps and fences what they return like
any other third-party output. Servers without resources add no tools and no tokens.
"""
from __future__ import annotations

from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from ..types import ToolSchema
from .base import Tool, ToolContext, ToolError
from .mcp import MCPError

FLAG = register_flag("mcp_resources", "Give the agent mcp_list_resources and mcp_read_resource when a loaded MCP "
                     "server offers resources, so published docs and resource links returned by tools can be read",
                     area="tools")


def _clients(agent) -> dict[str, Any]:
    out = {}
    for t in agent.registry.all():
        c = getattr(t, "mcp_client", None)
        if c is not None and c.has_resources():
            out[c.name] = c
    return out


def _pick(clients: dict, server: str | None, uri: str | None, seen: dict) -> Any:
    if server:
        if server not in clients:
            raise ToolError(f"No MCP server named {server!r} offers resources.",
                            "Servers with resources: " + ", ".join(sorted(clients)))
        return clients[server]
    if len(clients) == 1:
        return next(iter(clients.values()))
    if uri and uri in seen:
        return clients[seen[uri]]
    raise ToolError("Several MCP servers offer resources; say which one.",
                    "Pass server, one of: " + ", ".join(sorted(clients)))


def make_tools(mw: "McpResources") -> list[Tool]:
    def list_resources(ctx: ToolContext, args: dict[str, Any]) -> str:
        clients = _clients(ctx.agent)
        names = [args["server"]] if args.get("server") else sorted(clients)
        lines = []
        for name in names:
            c = _pick(clients, name, None, mw.seen)
            try:
                res, templates, nxt = c.list_resources(args.get("cursor") if args.get("server") else None)
            except MCPError as e:
                lines.append(f"{name}: could not list resources ({e})")
                continue
            lines.append(f"{name}:")
            for r in res:
                mw.seen[r.get("uri", "")] = name
                extra = " | ".join(x for x in (r.get("mimeType", ""), (r.get("description") or "")[:120]) if x)
                lines.append(f"  {r.get('uri')}  {r.get('name', '')}" + (f"  ({extra})" if extra else ""))
            for t in templates:
                lines.append(f"  template {t.get('uriTemplate')}  {t.get('name', '')}"
                             + (f"  ({(t.get('description') or '')[:120]})" if t.get("description") else ""))
            if nxt:
                lines.append(f"  more: call again with server={name!r}, cursor={nxt!r}")
            if not res and not templates:
                lines.append("  (none)")
        return "\n".join(lines)

    def read_resource(ctx: ToolContext, args: dict[str, Any]) -> str:
        uri = str(args.get("uri", "")).strip()
        if not uri:
            raise ToolError("uri is required.", "Copy a URI from mcp_list_resources or from a resource link.")
        c = _pick(_clients(ctx.agent), args.get("server"), uri, mw.seen)
        try:
            contents = c.read_resource(uri)
        except MCPError as e:
            raise ToolError(f"Could not read {uri}: {e}", "Check the URI with mcp_list_resources.")
        parts = []
        for item in contents:
            if "text" in item:
                parts.append(item["text"])
            elif "blob" in item:
                parts.append(f"[binary {item.get('mimeType', 'data')}, {len(item['blob'])} base64 chars, not shown]")
        if ctx.agent is not None:
            ctx.agent.stats["mcp_resource_reads"] = ctx.agent.stats.get("mcp_resource_reads", 0) + 1
        return "\n".join(parts) or "(empty resource)"

    lst = Tool(ToolSchema("mcp_list_resources", "List documents and data that MCP servers publish as resources "
                          "(URI, name, type), plus URI templates.",
                          {"type": "object", "properties": {"server": {"type": "string"}, "cursor": {"type": "string"}}},
                          examples=[{}]), list_resources, read_only=True)
    rd = Tool(ToolSchema("mcp_read_resource", "Read one MCP resource by URI, from mcp_list_resources or a resource "
                         "link in a tool result. Give server when several servers offer resources.",
                         {"type": "object", "properties": {"uri": {"type": "string"}, "server": {"type": "string"}},
                          "required": ["uri"]},
                         examples=[{"uri": "docs://schema"}]), read_resource, read_only=True)
    for t in (lst, rd):
        t.external = True  # type: ignore[attr-defined]  # third-party content: result_shaping fences it
    return [lst, rd]


@register(FLAG)
class McpResources(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.seen: dict[str, str] = {}  # uri -> server, from listings

    def tools(self, agent) -> list:
        return make_tools(self) if _clients(agent) else []
