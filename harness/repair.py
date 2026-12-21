"""Tool-argument parsing, repair and validation."""
from __future__ import annotations

import ast
import json
import re
from typing import Any

from .tools.base import ToolError
from .types import ToolSchema


def _try_json(s: str) -> Any:
    try:
        return json.loads(s)
    except (json.JSONDecodeError, TypeError, RecursionError):  # RecursionError: thousands of nested brackets
        return None


def repair_json(raw: str) -> dict | None:
    """Best-effort repair of the malformed JSON models commonly emit."""
    s = raw.strip()
    # strip markdown fences / leading prose
    m = re.search(r"```(?:json)?\s*(.*?)```", s, re.S)
    if m:
        s = m.group(1).strip()
    if "{" in s:
        s = s[s.index("{"):]
    candidates = [s]
    s2 = re.sub(r",\s*([}\]])", r"\1", s)  # trailing commas
    candidates.append(s2)
    # balance braces of a truncated object
    opens, closes = s2.count("{"), s2.count("}")
    if opens > closes:
        candidates.append(s2 + "}" * (opens - closes))
    # unquoted keys
    candidates.append(re.sub(r"([{,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:", r'\1"\2":', s2))
    for c in candidates:
        v = _try_json(c)
        if isinstance(v, dict):
            return v
    # python-literal dicts: single quotes, True/False/None
    for c in candidates:
        try:
            v = ast.literal_eval(c)
            if isinstance(v, dict):
                json.dumps(v)  # a set, bytes or complex inside would break checkpoints and traces later
                return v
        # literal_eval also raises TypeError ("{{{" balances to a set holding a dict), RecursionError and
        # MemoryError on deep nesting; any of these means "not repairable", never a crashed run
        except (ValueError, SyntaxError, TypeError, RecursionError, MemoryError):
            continue
    return None


def parse_args(raw: str | None, parsed: dict | None, repair: bool) -> tuple[dict, bool]:
    """Returns (args, repaired?). Raises ToolError if unparseable."""
    if raw is None:
        return dict(parsed or {}), False
    v = _try_json(raw)
    if isinstance(v, dict):
        return v, False
    if repair:
        v = repair_json(raw)
        if v is not None:
            return v, True
    raise ToolError(
        f"Tool arguments are not valid JSON: {raw[:200]!r}",
        'Send arguments as a JSON object with double-quoted keys and no trailing commas, e.g. {"path": "a.py"}.',
    )


_TYPES = {"string": str, "integer": int, "boolean": bool, "object": dict, "array": list, "number": (int, float)}


def validate(schema: ToolSchema, args: dict) -> dict:
    props = schema.parameters.get("properties", {})
    required = schema.parameters.get("required", [])
    missing = [r for r in required if r not in args]
    example = json.dumps(schema.examples[0]) if schema.examples else ""
    if missing:
        raise ToolError(
            f"{schema.name}: missing required argument(s): {', '.join(missing)}.",
            f"Required: {', '.join(required)}." + (f" Example: {example}" if example else ""),
        )
    out = dict(args)
    for k, v in args.items():
        spec = props.get(k)
        if not isinstance(spec, dict):
            continue  # no spec, or a bare true/false schema: nothing to check here
        ty = spec.get("type", "")
        # JSON Schema and MCP allow a list of types ("type": ["string", "null"]); a list used to crash the lookup
        # (unhashable) and fail every call to such a tool before it ran (found by ws/tools round 97, lead round 26).
        names = [n for n in (ty if isinstance(ty, list) else [ty]) if isinstance(n, str)]
        if v is None and "null" in names:
            continue
        py: list[type] = []
        for n in names:
            t = _TYPES.get(n)
            if t:
                py.extend(t if isinstance(t, tuple) else (t,))
        if not py or isinstance(v, tuple(py)):
            continue
        # light coercion for common slips ("5" -> 5), only where exactly one type would take the value
        want = [n for n in names if n != "null"]
        if want == ["integer"] and isinstance(v, str) and v.strip().lstrip("-").isdigit():
            out[k] = int(v)
        elif want == ["boolean"] and isinstance(v, str) and v.lower() in ("true", "false"):
            out[k] = v.lower() == "true"
        else:
            shown = " or ".join(want) if want else str(ty)
            raise ToolError(f"{schema.name}: argument {k!r} should be {shown}, got {type(v).__name__}.",
                            f"Example: {example}" if example else "")
    return out
