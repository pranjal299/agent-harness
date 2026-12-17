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
    except (json.JSONDecodeError, TypeError):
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
                return v
        except (ValueError, SyntaxError):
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
        if spec is None:
            continue
        t = _TYPES.get(spec.get("type", ""))
        if t is None or isinstance(v, t):
            continue
        # light coercion for common slips ("5" -> 5)
        if spec.get("type") == "integer" and isinstance(v, str) and v.strip().lstrip("-").isdigit():
            out[k] = int(v)
        elif spec.get("type") == "boolean" and isinstance(v, str) and v.lower() in ("true", "false"):
            out[k] = v.lower() == "true"
        else:
            raise ToolError(f"{schema.name}: argument {k!r} should be {spec.get('type')}, got {type(v).__name__}.",
                            f"Example: {example}" if example else "")
    return out
