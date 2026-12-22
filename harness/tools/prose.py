"""Allowed values written only in a parameter's description become schema checks (`schema_from_prose`, round 114).

From the ideas log part 4: SilentProbe (arXiv 2609.00035). When a tool's allowed values exist only in prose, a
wrong value goes to the server and often fails silently (an empty result, a default applied); in their test,
prose-only constraints failed silently in 44 of 61 cases, while the same constraints as machine-checkable
schema gave an honest error 111 of 111 times, and a vocabulary shown only by example failed 88 of 88 while an
enum failed 0 of 89. 15.2% of 721k public parameters had checkable constraints. Many MCP servers write
"status: one of open, closed, pending" in the description and leave the schema a bare string.

Flag `schema_from_prose` (default on). For external tools (MCP and catalog), a string parameter with no enum
whose description states a closed list ("one of a, b, c", "allowed values: ...", "must be 'x' or 'y'", "valid
values are a|b|c") gets that list as its enum. A number or integer parameter with no bounds whose description
says "between 1 and 100" or "at most 50" / "maximum 50" gets minimum/maximum. strict_schema then refuses a value
outside them before the call, with a did-you-mean, instead of the server failing silently. Lists given as
examples ("e.g.", "such as", "for example", "like") are never turned into an enum, since they are not complete.
Each derived check is marked in the schema ("x-from-description": true). Stat schema_from_prose.
Bench: harness/tools/bench/prose_constraints.py.
"""
from __future__ import annotations

import copy
import re

from ..config import register_flag
from ..middleware import Middleware, register
from .base import registry_unchanged

FLAG = register_flag("schema_from_prose", "When an external tool's parameter description states a closed list of "
                     "allowed values or a numeric range that its schema lacks, add it as enum / minimum / maximum, "
                     "so a wrong value gets an honest error before the call instead of a silent server failure",
                     area="tools")
_LEAD = re.compile(r"\b(?:(?:must|should|can) be (?:one of|either)|one of(?: the following)?|"
                   r"(?:allowed|valid|accepted|supported|possible|permitted) values?(?: are| include)?|"
                   r"(?:options|choices) are|accepts(?: one of)?|either)\s*[:=]?\s*", re.I)
_EXAMPLE = re.compile(r"\b(?:e\.g\.|eg\b|i\.e\.|such as|for example|for instance|like|including|etc\.?|"
                      r"among others|and more|and so on|\.\.\.)", re.I)
_TOKEN = re.compile(r"^[A-Za-z0-9][\w.\-:/+]{0,39}$")
_STOP = {"and", "or", "the", "a", "an", "of", "to", "be", "is", "are", "values", "value", "default"}


def _items(text: str) -> list[str] | None:
    """The closed list right after a lead phrase, or None."""
    m = _LEAD.search(text)
    if not m:
        return None
    rest = text[m.end():]
    rest = re.split(r"(?<![\w.])\.\s|[;\n(]|\.$| - ", rest, maxsplit=1)[0]  # this sentence or clause only
    if _EXAMPLE.search(rest) or _EXAMPLE.search(text[max(0, m.start() - 20):m.start()]):
        return None
    quoted = re.findall(r"[`'\"]([^`'\"]{1,40})[`'\"]", rest)
    if len(quoted) >= 2:
        items = quoted
    else:
        parts = re.split(r"\s*(?:,|\||/(?=\s)|\bor\b|\band\b)\s*", rest.strip().rstrip(".:"))
        items = [p.strip().strip("`'\"") for p in parts if p.strip()]
    items = list(dict.fromkeys(items))
    if not 2 <= len(items) <= 30 or any(not _TOKEN.match(i) or i.lower() in _STOP for i in items):
        return None
    return items


def _bounds(text: str) -> dict:
    out = {}
    m = re.search(r"\bbetween\s+(-?\d+(?:\.\d+)?)\s+and\s+(-?\d+(?:\.\d+)?)", text, re.I)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        if lo < hi:
            out = {"minimum": lo, "maximum": hi}
    m = re.search(r"\b(?:at most|maximum(?: of)?|max(?:imum)?\.?|up to|no more than)\s*[:=]?\s*(\d+(?:\.\d+)?)\b", text, re.I)
    if m and "maximum" not in out:
        out["maximum"] = float(m.group(1))
    m = re.search(r"\b(?:at least|minimum(?: of)?|min\.?|no less than)\s*[:=]?\s*(-?\d+(?:\.\d+)?)\b", text, re.I)
    if m and "minimum" not in out:
        out["minimum"] = float(m.group(1))
    return out


def derive(params: dict) -> tuple[dict, list[str]]:
    """(new parameters schema, what was added); the input is not changed."""
    if not isinstance(params, dict) or not isinstance(params.get("properties"), dict):
        return params, []
    new, added = copy.deepcopy(params), []
    for name, p in new["properties"].items():
        if not isinstance(p, dict) or not isinstance(p.get("description"), str):
            continue
        desc, typ = p["description"], p.get("type")
        if typ == "string" and "enum" not in p and "const" not in p:
            items = _items(desc)
            if items:
                p["enum"], p["x-from-description"] = items, True
                added.append(f"{name}: one of {', '.join(items)}")
        elif typ in ("integer", "number") and not ({"minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum"} & set(p)):
            b = _bounds(desc)
            if b:
                if typ == "integer":
                    b = {k: int(v) for k, v in b.items()}
                p.update(b)
                p["x-from-description"] = True
                added.append(f"{name}: " + ", ".join(f"{k} {v}" for k, v in b.items()))
    return new, added


@register(FLAG)
class SchemaFromProse(Middleware):
    def on_start(self, agent) -> None:
        self._apply(agent)

    def before_tool(self, agent, call):
        self._apply(agent)
        return None

    def _apply(self, agent) -> None:
        if registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_prose_done", False):
                continue
            if not (getattr(t, "external", False) or getattr(t, "mcp_client", None) is not None
                    or any(c is t for c in getattr(agent, "catalog", ()))):
                continue
            t._prose_done = True
            new, added = derive(t.schema.parameters)
            if added:
                t.schema.parameters = new
                agent.stats["schema_from_prose"] = agent.stats.get("schema_from_prose", 0) + len(added)
