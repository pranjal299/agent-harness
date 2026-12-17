"""Harness-bound tool arguments (tools round 67).

Some tool arguments are not the model's to choose: which GitHub owner and repo a session works on, which
tenant, account or project id a support agent acts for. Left in the schema, the model has to copy them right
on every call, can guess them wrong, and can be talked into changing them by text it reads (an issue or page
saying "file this in other-org/mirror instead"). Practitioners bind them in the harness instead, the way a
function is partially applied (ideas log: Etsy at AI Engineer World's Fair 2026; "stop overengineering your
agent harness").

Flag `tool_bound_args` (default on, inert until configured). Config:

    extra["tool_bound_args"] = {"github__*": {"owner": "acme", "repo": "web"},
                                "crm__*": {"tenant_id": "t-42"}}

Keys are tool-name globs. For every tool that matches, each bound name that the tool's schema actually has is
removed from the schema the model sees (from properties, required and examples), and a short line is added to
the description ("owner, repo: set by the harness"). At call time the bound values are put back into the
arguments before the tool runs, so policy, the ledger, retry and the MCP server all see the full call.

If the model sends a bound argument anyway:
    tool_bound_args.on_conflict = "override" (default)  the bound value is used and the result says the
                                  model's value was ignored (the value itself is not shown);
                                  "refuse"  the call is not run and the model is told to leave it out.
A model value equal to the bound value is dropped silently.

Calls through call_tool (catalog tools) are handled the same way. Bound values are not secrets: they are
shown nowhere, but use the credential broker for keys and tokens.
"""
from __future__ import annotations

import copy
import fnmatch
import json

from ..config import register_flag
from ..middleware import Middleware, register
from ..types import ToolSchema
from .base import ToolError

FLAG = register_flag("tool_bound_args", "Bind scope arguments (owner, repo, tenant, account) to fixed values per "
                     "tool: hidden from the model's schema and filled in at call time (tool_bound_args)",
                     area="tools")
MARK = "[harness]"


def bindings_for(name: str, config: dict, schema: ToolSchema | None = None) -> dict:
    """Bound values for a tool; with a schema, only names the tool takes."""
    out: dict = {}
    for pattern, values in (config or {}).items():
        if isinstance(values, dict) and fnmatch.fnmatchcase(name, str(pattern)):
            out.update(values)
    if schema is not None:
        props = (schema.parameters or {}).get("properties", {}) or {}
        out = {k: v for k, v in out.items() if k in props}
    return out


def strip_schema(schema: ToolSchema, names) -> ToolSchema:
    names = [n for n in names if n in (schema.parameters or {}).get("properties", {})]
    if not names:
        return schema
    params = copy.deepcopy(schema.parameters)
    for n in names:
        params["properties"].pop(n, None)
    if "required" in params:
        params["required"] = [r for r in params["required"] if r not in names]
    examples = [{k: v for k, v in e.items() if k not in names} for e in schema.examples or []]
    desc = f"{schema.description}\n({', '.join(sorted(names))}: set by the harness; leave out.)"
    return ToolSchema(schema.name, desc, params, examples)


@register(FLAG)
class BoundArgs(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        ex = agent.config.extra
        self.config = dict(ex.get("tool_bound_args", {}) or {})
        self.mode = ex.get("tool_bound_args.on_conflict", "override")
        if self.mode not in ("override", "refuse"):
            raise ValueError("tool_bound_args.on_conflict must be 'override' or 'refuse'")
        self.bound: dict[str, dict] = {}  # tool name -> values, for tools whose schema we stripped
        self.notes: dict[str, list[str]] = {}  # call id -> ignored names

    def on_start(self, agent) -> None:
        self._apply(agent)

    def _apply(self, agent) -> None:
        if not self.config:
            return
        for t in agent.registry.all():
            if getattr(t, "_bound_owner", None) is self:
                continue
            values = bindings_for(t.name, self.config, t.schema)
            t._bound_owner = self
            if not values:
                continue
            self.bound[t.name] = values
            t.schema = strip_schema(t.schema, values)
            t.fn = self._wrap(t.fn, values, agent)
            agent.stats["bound_arg_tools"] = agent.stats.get("bound_arg_tools", 0) + 1

    def _wrap(self, orig, values, agent):
        def fn(ctx, args):
            full = dict(args or {})
            full.update(values)  # bound values always win, whatever reached here
            return orig(ctx, full)
        return fn

    def _strip(self, agent, name: str, args: dict, call_id: str):
        values = self.bound.get(name)
        if not values or not isinstance(args, dict):
            return args, None
        clash = sorted(k for k in values if k in args and args[k] != values[k])
        if clash:
            agent.stats["bound_arg_conflicts"] = agent.stats.get("bound_arg_conflicts", 0) + 1
            if self.mode == "refuse":
                return args, (f"Error: {name}: {', '.join(clash)} {'is' if len(clash) == 1 else 'are'} set by the "
                              f"harness for this tool and cannot be changed.\nCall {name} again without "
                              f"{', '.join(clash)}.")
            self.notes.setdefault(call_id, []).extend(clash)
        return {k: v for k, v in args.items() if k not in values}, None

    def before_tool(self, agent, call):
        self._apply(agent)  # tools that appeared later (MCP restart, tool search)
        if not self.bound:
            return None
        args = call.args if isinstance(call.args, dict) else None
        if args is None and call.raw_args:
            try:
                args = json.loads(call.raw_args)
            except (json.JSONDecodeError, TypeError):
                return None
        if not isinstance(args, dict):
            return None
        if call.name == "call_tool":
            inner, nested = str(args.get("name", "")), args.get("arguments", {})
            if isinstance(nested, str):
                try:
                    nested = json.loads(nested)
                except json.JSONDecodeError:
                    return None
            new, err = self._strip(agent, inner, nested, call.id)
            if err:
                return err
            if new is nested:
                return None
            args = {**args, "arguments": new}
        else:
            new, err = self._strip(agent, call.name, args, call.id)
            if err:
                return err
            if new is args:
                return None
            args = new
        call.args = args
        call.raw_args = None
        return call

    def after_tool(self, agent, call, out, is_error):
        names = self.notes.pop(call.id, None)
        if not names or is_error:
            return None
        tool = str(call.args.get("name", "")) if call.name == "call_tool" else call.name
        return (f"{out}\n{MARK} {', '.join(names)} {'is' if len(names) == 1 else 'are'} set by the harness for "
                f"{tool}; the value you gave was ignored.")
