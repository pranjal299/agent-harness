"""A small stdlib JSON-schema validator with model-readable error messages.

Covers the subset tools actually use: type, required, properties,
additionalProperties, enum, const, minimum/maximum, minLength/maxLength,
pattern, items, minItems/maxItems, anyOf/oneOf (shallow), default.

Errors are written for the model, not for a developer: each one names the
argument path, what was wrong, and what would be accepted, so the model can
fix its call in one step (MCP SEP-1303).
"""
from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass

_TYPES = {
    "string": str, "integer": int, "number": (int, float), "boolean": bool,
    "array": list, "object": dict, "null": type(None),
}


@dataclass
class ArgError:
    path: str
    message: str
    hint: str = ""


def _type_ok(value, t) -> bool:
    if isinstance(t, list):
        return any(_type_ok(value, x) for x in t)
    py = _TYPES.get(t)
    if py is None:
        return True
    if t in ("integer", "number") and isinstance(value, bool):
        return False
    if t == "integer" and isinstance(value, float):
        return value.is_integer()
    return isinstance(value, py)


def _coerce(value, t):
    """Return (ok, coerced) for obviously-intended values."""
    if isinstance(t, list):
        for x in t:
            ok, v = _coerce(value, x)
            if ok:
                return ok, v
        return False, value
    try:
        if isinstance(value, str):
            s = value.strip()
            if t == "integer" and re.fullmatch(r"[-+]?\d+", s):
                return True, int(s)
            if t == "number" and re.fullmatch(r"[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?", s):
                return True, float(s) if any(c in s for c in ".eE") else int(s)
            if t == "boolean" and s.lower() in ("true", "false"):
                return True, s.lower() == "true"
            if t in ("array", "object") and s[:1] in "[{":
                v = json.loads(s)
                if _type_ok(v, t):
                    return True, v
            if t == "array":
                return True, [value]
        if t == "string" and isinstance(value, (int, float)) and not isinstance(value, bool):
            return True, str(value)
        if t == "integer" and isinstance(value, float) and value.is_integer():
            return True, int(value)
    except (ValueError, json.JSONDecodeError):
        pass
    return False, value


def _short(v, n=60) -> str:
    s = json.dumps(v, default=str)
    return s if len(s) <= n else s[: n - 3] + "..."


def validate(args, schema: dict, coerce: bool = True, path: str = "", lists: bool = False
             ) -> tuple[object, list[ArgError]]:
    """Validate (and optionally coerce/fill defaults in) args.

    Returns (possibly-coerced args, errors). Never raises on bad input. `lists` turns on list_shape_repair
    (listshape.py) for strings sent as arrays and arrays sent as strings.
    """
    errors: list[ArgError] = []
    value = _validate(args, schema or {}, coerce, path or "$", errors, lists)
    return value, errors


def _validate(value, schema, coerce, path, errors, lists=False):
    if "anyOf" in schema or "oneOf" in schema:
        options = schema.get("anyOf") or schema.get("oneOf")
        for opt in options:
            sub: list[ArgError] = []
            v = _validate(value, opt, coerce, path, sub, lists)
            if not sub:
                return v
        errors.append(ArgError(path, f"does not match any allowed form (got {_short(value)})",
                               "allowed forms: " + "; ".join(_describe(o) for o in options)))
        return value

    t = schema.get("type")
    if lists and coerce and t == "array" and isinstance(value, str) and value.strip()[:1] not in "[{":
        from .listshape import split_list
        status, v = split_list(value, schema)
        if status == "ask":
            errors.append(ArgError(path, f"expected an array, got a string with separators {_short(value)}", v))
            return value
        value = v
    elif lists and coerce and t == "string" and isinstance(value, list):
        from .listshape import join_list
        ok, v = join_list(value, schema)
        if ok:
            value = v
    if t is not None and not _type_ok(value, t):
        ok, v = _coerce(value, t) if coerce else (False, value)
        if ok:
            value = v
        else:
            errors.append(ArgError(path, f"expected {_tname(t)}, got {_tname_of(value)} {_short(value)}",
                                   _example_hint(schema)))
            return value

    if "const" in schema and value != schema["const"]:
        errors.append(ArgError(path, f"must be {_short(schema['const'])}"))
    if "enum" in schema and value not in schema["enum"]:
        close = difflib.get_close_matches(str(value), [str(e) for e in schema["enum"]], n=1)
        hint = "allowed values: " + ", ".join(_short(e) for e in schema["enum"])
        if close:
            hint = f"did you mean {close[0]!r}? " + hint
        errors.append(ArgError(path, f"{_short(value)} is not an allowed value", hint))

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(ArgError(path, f"must be at least {schema['minLength']} characters"))
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(ArgError(path, f"must be at most {schema['maxLength']} characters (got {len(value)})"))
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(ArgError(path, f"does not match the required pattern {schema['pattern']!r}"))
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(ArgError(path, f"must be >= {schema['minimum']} (got {value})"))
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(ArgError(path, f"must be <= {schema['maximum']} (got {value})"))

    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(ArgError(path, f"needs at least {schema['minItems']} items"))
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(ArgError(path, f"allows at most {schema['maxItems']} items (got {len(value)})"))
        if isinstance(schema.get("items"), dict):
            value = [_validate(v, schema["items"], coerce, f"{path}[{i}]", errors, lists) for i, v in enumerate(value)]

    if isinstance(value, dict):
        props = schema.get("properties", {})
        value = dict(value)
        for req in schema.get("required", []):
            if req not in value:
                sub = props.get(req, {})
                desc = sub.get("description", "")
                errors.append(ArgError(f"{path}.{req}", "is a missing required argument",
                                       f"provide {_tname(sub.get('type', 'any'))}"
                                       + (f" ({desc})" if desc else "")))
        for k in list(value):
            if k in props:
                value[k] = _validate(value[k], props[k], coerce, f"{path}.{k}", errors, lists)
            elif schema.get("additionalProperties") is False:
                close = difflib.get_close_matches(k, list(props), n=1)
                hint = (f"did you mean {close[0]!r}? " if close else "") + \
                       "known arguments: " + ", ".join(props)
                errors.append(ArgError(f"{path}.{k}", "is not a known argument", hint))
        for k, sub in props.items():
            if k not in value and "default" in sub:
                value[k] = sub["default"]
    return value


def _tname(t) -> str:
    if isinstance(t, list):
        return " or ".join(_tname(x) for x in t)
    return {"integer": "an integer", "number": "a number", "string": "a string",
            "boolean": "true/false", "array": "an array", "object": "an object",
            "null": "null"}.get(t, str(t))


def _tname_of(v) -> str:
    for name, py in (("boolean", bool), ("integer", int), ("number", float), ("string", str),
                     ("array", list), ("object", dict)):
        if isinstance(v, py):
            return name
    return "null" if v is None else type(v).__name__


def _example_hint(schema) -> str:
    if "enum" in schema:
        return "allowed values: " + ", ".join(_short(e) for e in schema["enum"])
    if "examples" in schema:
        return "example: " + _short(schema["examples"][0])
    ex = {"integer": 10, "number": 1.5, "string": "\"text\"", "boolean": "true",
          "array": "[...]", "object": "{...}"}.get(schema.get("type") if isinstance(schema.get("type"), str) else "", None)
    return f"example: {ex}" if ex is not None else ""


def _describe(schema) -> str:
    t = schema.get("type", "any")
    return _tname(t)


def format_errors(tool_name: str, errors: list[ArgError], hints: bool = True,
                  example: dict | None = None) -> tuple[str, str]:
    """Return (message, hint) in the harness's ToolError shape."""
    lines = [f"Invalid arguments for {tool_name}; the tool was not run."]
    for e in errors:
        path = e.path[2:] if e.path.startswith("$.") else ("(arguments)" if e.path == "$" else e.path)
        line = f"- {path} {e.message}"
        if hints and e.hint:
            line += f" ({e.hint})"
        lines.append(line)
    hint = ""
    if hints:
        hint = "Fix these and call it again."
        if example is not None:
            hint += " Example of valid input: " + json.dumps(example, sort_keys=True)
    return "\n".join(lines), hint
