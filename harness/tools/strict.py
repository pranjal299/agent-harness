"""strict_schema: validate tool arguments against the full JSON schema before running a tool.

The core validator (harness/repair.py) checks required arguments and top-level types. This
middleware runs first and adds what models actually get wrong: misspelled argument names
(with a did-you-mean), values outside an enum (with the closest allowed value), nested objects
and array items, numeric ranges, and arguments the tool does not take. Every problem in the
call is reported at once, as a tool result the model can act on (MCP SEP-1303), and the tool is
not run. Obvious slips ("5" for 5, "true" for true, a JSON string holding an object) are
coerced instead of rejected.

For catalog tools reached through call_tool, the nested `arguments` are validated against the
catalog tool's own schema.

Params (HarnessConfig.extra):
    strict_schema.coerce          (default True)  coerce obvious type slips
    strict_schema.reject_unknown  (default True)  treat unknown argument names as errors when
                                                  the schema does not say additionalProperties
"""
from __future__ import annotations

import copy
import json

from ..config import register_flag
from ..middleware import Middleware, register
from ..repair import parse_args
from .base import ToolError
from .schema import format_errors, validate

FLAG = register_flag(
    "strict_schema",
    "Validate tool arguments against the full JSON schema (names, enums, nesting, ranges) with "
    "did-you-mean fixes, all problems reported in one readable tool result",
    area="tools",
)


def _effective_schema(params: dict, reject_unknown: bool) -> dict:
    s = copy.deepcopy(params or {"type": "object", "properties": {}})
    if reject_unknown and s.get("type") == "object" and "additionalProperties" not in s and s.get("properties"):
        s["additionalProperties"] = False
    return s


def check(schema, args: dict, cfg) -> tuple[dict, str | None]:
    """Validate args for a ToolSchema. Returns (coerced args, error text or None)."""
    extra = getattr(cfg, "extra", {}) or {}
    coerce = extra.get("strict_schema.coerce", True)
    reject_unknown = extra.get("strict_schema.reject_unknown", True)
    eff = _effective_schema(schema.parameters, reject_unknown)
    value, errors = validate(args, eff, coerce=coerce)
    if not errors:
        return value, None
    hints = getattr(cfg, "actionable_errors", True)
    msg, hint = format_errors(schema.name, errors, hints=hints,
                              example=schema.examples[0] if (hints and schema.examples) else None)
    return value, "Error: " + msg + (f"\n{hint}" if hint else "")


@register(FLAG)
class StrictSchema(Middleware):
    def before_tool(self, agent, call):
        tool = agent.registry.get(call.name)
        if tool is None:
            return None  # the core reports unknown tools
        try:
            args, repaired = parse_args(call.raw_args, call.args, agent.config.repair_tool_args)
        except ToolError:
            return None  # the core reports unparseable JSON
        if repaired:
            agent.stats["repaired_args"] += 1
        args, err = check(tool.schema, args, agent.config)
        if err:
            agent.stats["tool_errors"] += 1
            agent.stats["schema_rejections"] = agent.stats.get("schema_rejections", 0) + 1
            return err
        if call.name == "call_tool":
            inner = agent.registry.get(str(args.get("name", "")))
            nested = args.get("arguments", {})
            if isinstance(nested, str):
                try:
                    nested = json.loads(nested)
                except json.JSONDecodeError:
                    nested = None
            if inner is not None and isinstance(nested, dict):
                nested, err = check(inner.schema, nested, agent.config)
                if err:
                    agent.stats["tool_errors"] += 1
                    agent.stats["schema_rejections"] = agent.stats.get("schema_rejections", 0) + 1
                    return err
                args["arguments"] = nested
        call.args = args
        call.raw_args = None  # args are parsed and coerced now; stop the core re-parsing raw text
        return call
