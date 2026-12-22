"""Model-selected result fields for MCP tools with an output schema (tools round 46).

Idea: MCP-SD ("abstract domains": the model names the parts of a result it wants, the rest is withheld and
passed out of band) and the IETF ADOL draft (`requireOutput`), both from the ideas log, which report 83 to
93% fewer result tokens. A tool that lists issues returns every field of every issue (bodies, URLs, avatar
links, node ids) when the task needs a number and a title. result_shaping (round 9) then keeps the first 25
items and cuts at the output cap, so a long list loses its tail, not its padding.

With the flag on, every MCP tool that declares an outputSchema gets an optional argument

    result_fields: ["items.number", "items.title"]

made of dot paths into its output (through arrays: `items.title` is the title of each item). The harness
removes the argument before calling the server, checks each path against the schema first (an unknown path
is refused with the list of valid ones, before anything runs), and returns only those fields of
structuredContent as compact JSON. The whole result is saved to `.harness/spill/<tool>_<n>.json`, named in a
one-line note placed first (so an output cap cannot cut it), so another field costs a read_file, not a second call. The tool's description gets a short
list of its field paths so the model can pick (at most `result_fields.max_paths`, default 24).

A server that returns no structuredContent gets its text back unchanged with a note. Tools without an
outputSchema, and tools that already take an argument named result_fields, are left alone.

Stats: result_fields_used, result_fields_refused, result_fields_saved_tokens.
"""
from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

from .. import tokens
from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolContext, ToolError

FLAG = register_flag("mcp_result_fields", "MCP tools with an output schema accept result_fields (dot paths): only "
                     "those fields come back, the full result is saved to a file, unknown paths are refused "
                     "before the call", area="tools")
ARG = "result_fields"


def field_paths(schema: dict | None, prefix: str = "", depth: int = 4) -> list[str]:
    """Leaf-ish dot paths of an output schema; arrays are walked through, objects without properties are leaves."""
    if not isinstance(schema, dict) or depth < 0:
        return [prefix] if prefix else []
    if schema.get("type") == "array" or "items" in schema and "properties" not in schema:
        return field_paths(schema.get("items"), prefix, depth)
    props = schema.get("properties")
    if not isinstance(props, dict) or not props:
        return [prefix] if prefix else []
    out: list[str] = []
    for k, sub in props.items():
        p = f"{prefix}.{k}" if prefix else k
        kids = field_paths(sub, p, depth - 1)
        out += kids if kids else [p]
    return out


def valid_path(schema: dict | None, path: str) -> bool:
    """A path is valid when it names a field or an object/array that contains fields."""
    node: Any = schema
    for part in path.split("."):
        while isinstance(node, dict) and (node.get("type") == "array" or ("items" in node and "properties" not in node)):
            node = node.get("items")
        if not isinstance(node, dict) or part not in (node.get("properties") or {}):
            return False
        node = node["properties"][part]
    return True


def project(value: Any, paths: list[list[str]]) -> Any:
    if isinstance(value, list):
        return [project(v, paths) for v in value]
    if not isinstance(value, dict):
        return value
    groups: dict[str, list[list[str]]] = {}
    for p in paths:
        groups.setdefault(p[0], []).append(p[1:])
    out = {}
    for head, rests in groups.items():
        if head not in value:
            continue
        out[head] = value[head] if any(not r for r in rests) else project(value[head], [r for r in rests if r])
    return out


def _compact(v: Any) -> str:
    return json.dumps(v, separators=(",", ":"), ensure_ascii=False)


def _lines(v: Any) -> str:
    """Compact JSON with one list item per line, so a cap that cuts at a line break keeps whole items."""
    def lst(items: list) -> str:
        return "[\n" + ",\n".join(_compact(x) for x in items) + "\n]"
    if isinstance(v, list):
        return lst(v)
    if isinstance(v, dict) and any(isinstance(x, list) and len(x) > 1 for x in v.values()):
        parts = [f"{_compact(k)}:{lst(x) if isinstance(x, list) and len(x) > 1 else _compact(x)}" for k, x in v.items()]
        return "{\n" + ",\n".join(parts) + "\n}"
    return _compact(v)


def parse_fields(raw: Any, schema: dict) -> list[str] | None:
    """The requested paths, or None when not given; ToolError for a bad request (nothing has run yet)."""
    if raw is None or raw == [] or raw == "":
        return None
    if isinstance(raw, str):
        raw = [s.strip() for s in raw.split(",")]
    if not isinstance(raw, list) or not all(isinstance(x, str) for x in raw):
        raise ToolError(f"{ARG} must be a list of field paths.", 'Example: ["items.number", "items.title"]')
    paths = [q.strip().strip(".") for p in raw for q in p.split(",") if q.strip()]
    bad = [p for p in paths if not valid_path(schema, p)]
    if bad:
        raise ToolError(f"Unknown result field(s): {', '.join(bad)}. Nothing was run.",
                        "Valid paths: " + ", ".join(field_paths(schema)[:40]))
    return paths


def apply(ctx: ToolContext, tool_name: str, paths: list[str], text: str, structured: Any) -> str:
    agent = ctx.agent
    stats = agent.stats if agent is not None else {}
    if not structured:
        return text + f"\n[harness] This call returned no structured data, so {ARG} could not apply."
    full = json.dumps(structured, indent=1, ensure_ascii=False)
    ctx.spill_counter += 1
    p = ctx.state_dir / "spill" / f"{tool_name.replace('/', '_')}_{ctx.spill_counter}.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(full)
    ctx.read_state[str(p.resolve())] = ctx.digest(p)
    shown = _lines(project(structured, [x.split(".") for x in paths]))
    saved = max(0, tokens.count(text) - tokens.count(shown))
    stats["result_fields_used"] = stats.get("result_fields_used", 0) + 1
    stats["result_fields_saved_tokens"] = stats.get("result_fields_saved_tokens", 0) + saved
    # the note goes first so an output cap that cuts a long list cannot cut the pointer to the full result
    return (f"[harness] Only {', '.join(paths)} shown; the full result ({tokens.count(full)} tokens) is in "
            f"{ctx.rel(p.resolve())}. Read it for other fields instead of calling again.\n" + shown)


@register(FLAG)
class ResultFields(Middleware):
    """Adds the argument and the field list to each MCP tool's schema; the MCP call itself does the rest
    (harness/tools/mcp.py, so the structured result is at hand)."""

    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.max_paths = int(agent.config.extra.get("result_fields.max_paths", 24))
        self._augment(agent)

    def on_start(self, agent) -> None:
        self._augment(agent)

    def before_model(self, agent, req):
        self._augment(agent)  # MCP tools added mid-run (list_changed, mcp_config)
        return None

    def _augment(self, agent) -> None:
        for t in agent.registry.all():
            schema = getattr(t, "output_schema", None)
            if not schema or getattr(t, "_fields_owner", None) is self:
                continue
            t._fields_owner = self
            params = dict(t.schema.parameters or {"type": "object", "properties": {}})
            props = dict(params.get("properties") or {})
            if ARG in props:
                t.result_fields_ok = False
                continue
            paths = field_paths(schema)
            if not paths:
                continue
            props[ARG] = {"type": "array", "items": {"type": "string"},
                          "description": "Optional: return only these output fields (dot paths, a list or "
                                         "comma-separated); the full result is saved to a file"}
            params["properties"] = props
            listed = ", ".join(paths[: self.max_paths]) + (", ..." if len(paths) > self.max_paths else "")
            t.schema = replace(t.schema, parameters=params,
                               description=f"{t.schema.description} Output fields: {listed}.")
            t.result_fields_ok = True
