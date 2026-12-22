"""Explain an empty result when a filter value is spelled differently from the service's data
(flag empty_result_value_hints, tools round 119).

Many outside services match filter values exactly: status="Shipped" finds nothing when the data says "shipped",
priority="high-priority" nothing when it says "high". The service answers with an empty list and no error, and the
model reports that nothing exists. SilentProbe (arXiv 2609.00035, in the ideas log) found 88 of 88 scored attempts
failed when a parameter's allowed values were shown only by example, with agent loops detecting 12% and repairing
none; Datadog's agent-experience work (Dec 2026) made its empty results say whether to widen the search. Round 114
(schema_from_prose) covers values a description lists; this covers values the data itself has shown.

For each outside service (an MCP server, or a catalog tool's name prefix), the harness keeps the short string values
its read-only results have returned, by field name (identifier-like strings up to 64 characters, at most 200 per
field; a value with spaces is kept only up to three words in 24 characters, so a note never carries a sentence
from the server). When a read-only call to that service comes back empty (an empty list, a list field that is empty, a count
or total of 0, or a short "no results" / "not found" text), each string argument of the call is compared with the
values seen for a field of the same name (also with _filter, _eq, _in, filter_ and by_ taken off):

  * a value that matches a seen one after lower-casing and ignoring spaces, dashes, underscores and a final "s"
    gets a note naming the spelling the data uses;
  * otherwise, when the field has shown at most 10 distinct values and the sent one is not among them, the note
    lists them as the values seen so far, saying that others may exist.

The note is added to the tool's own result, inside its untrusted-data fence, since it quotes the service's values.
Nothing is re-sent and the empty result is kept as it is.
"""
from __future__ import annotations

import json
import re
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from .base import registry_unchanged
from .search import namespace_of

FLAG = register_flag("empty_result_value_hints", "When an outside read returns nothing, compare its string filter "
                     "values with values the same service returned earlier and name a near spelling or the values "
                     "seen so far", area="tools")

# values quoted back in a note: no spaces up to 64 characters, or up to three words in 24 characters, so a note
# does not carry sentences from the server
_IDENT = re.compile(r"^[\w.:@/+#-]{1,64}$|^(?=.{1,24}$)[\w'&-]+(?: [\w'&-]+){0,2}$")
_NONE_TEXT = re.compile(r"^\s*(?:no (?:results?|matches|matching \w+|records?|items?|rows?|data)(?: found)?|"
                        r"not found|nothing found|0 (?:results?|records?|items?|rows?)(?: found)?|\[\]|\{\})\s*\.?\s*$",
                        re.I)
_AFFIX = re.compile(r"(?:_filter|_eq|_in|_is|_equals)$|^(?:filter_|by_|where_)")
MAX_VALUES = 200
LIST_MAX = 10


def norm(v: str) -> str:
    s = re.sub(r"[\s_\-.]+", "", v.strip().lower())
    return s[:-1] if len(s) > 3 and s.endswith("s") else s


def _collect(obj: Any, into: dict[str, set[str]], depth: int = 0) -> None:
    if depth > 6:
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and _IDENT.match(v) and not v.startswith(("http://", "https://")):
                s = into.setdefault(str(k), set())
                if len(s) < MAX_VALUES:
                    s.add(v)
            elif isinstance(v, list) and v and all(isinstance(x, str) for x in v[:20]):
                s = into.setdefault(str(k), set())
                for x in v[:50]:
                    if _IDENT.match(x) and len(s) < MAX_VALUES:
                        s.add(x)
            else:
                _collect(v, into, depth + 1)
    elif isinstance(obj, list):
        for x in obj[:500]:
            _collect(x, into, depth + 1)


def is_empty(out: str) -> bool:
    text = out.strip()
    # tool results may be wrapped by the untrusted-data fence; look inside it
    m = re.search(r"<untrusted-data[^>]*>\n?(.*?)\n?</untrusted-data>", text, re.S)
    if m:
        text = m.group(1).strip()
    text = re.sub(r"\n\[harness\][^\n]*", "", text).strip()
    if len(text) < 200 and _NONE_TEXT.match(text):
        return True
    try:
        data = json.loads(text)
    except ValueError:
        return False
    if isinstance(data, list):
        return not data
    if isinstance(data, dict):
        lists = [v for v in data.values() if isinstance(v, list)]
        counts = [v for k, v in data.items() if k in ("count", "total", "total_count", "totalCount", "num_results",
                                                       "result_count") and isinstance(v, int)]
        if len(lists) == 1 and not lists[0]:
            return True
        if not lists and counts and counts[0] == 0:
            return True
    return False


def _parse(out: str):
    text = out
    m = re.search(r"<untrusted-data[^>]*>\n?(.*?)\n?</untrusted-data>", out, re.S)
    if m:
        text = m.group(1)
    try:
        return json.loads(text.strip())
    except ValueError:
        return None


def hint(server: str, args: dict[str, Any], seen: dict[str, set[str]]) -> str:
    near, lists = [], []
    for a, v in args.items():
        if not isinstance(v, str) or not v.strip():
            continue
        fields = [a] + ([_AFFIX.sub("", a)] if _AFFIX.sub("", a) != a else [])
        for f in fields:
            vals = seen.get(f)
            if not vals or v in vals:
                continue
            match = sorted(w for w in vals if norm(w) == norm(v))
            if match:
                near.append(f'{a} "{v}" is spelled "{match[0]}" in earlier results')
                break
            if len(vals) <= LIST_MAX:
                lists.append(f"{f}: " + ", ".join(f'"{w}"' for w in sorted(vals)))
                break
    if near:
        return (f"[harness] This came back empty. {server} may match values exactly: " + "; ".join(near) +
                ". Try that spelling before concluding there is nothing.")
    if lists:
        return (f"[harness] This came back empty. Values {server} has returned so far for the filter you used ("
                + "; ".join(lists) + ") do not include what you sent; other values may exist.")
    return ""


@register(FLAG)
class EmptyResultValueHints(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.seen: dict[str, dict[str, set[str]]] = {}

    def _server(self, t) -> str | None:
        if not t.read_only:
            return None
        c = getattr(t, "mcp_client", None)
        if c is not None:
            return getattr(c, "name", None) or namespace_of(t)
        if getattr(t, "external", False) or t.deferred or any(x is t for x in getattr(self.agent, "catalog", ()) or ()):
            return namespace_of(t) or None
        return None

    def on_start(self, agent) -> None:
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)
        return None

    def _wrap_all(self, agent) -> None:
        # wrap the tool itself: later shaping (tables, trimming) changes the result before after_tool sees it
        if registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_valuehints_owner", None) is self:
                continue
            server = self._server(t)
            if not server:
                continue
            t._valuehints_owner = self
            t.fn = self._wrap(t.fn, server, agent)

    def _wrap(self, orig, server, agent):
        def fn(ctx, args):
            out = orig(ctx, args)
            text = out if isinstance(out, str) else json.dumps(out, default=str) if isinstance(out, (dict, list)) \
                else None
            if text is None:
                return out
            seen = self.seen.setdefault(server, {})
            if is_empty(text):
                note = hint(server, args or {}, seen)
                if note:
                    agent.stats["empty_result_value_hints"] = agent.stats.get("empty_result_value_hints", 0) + 1
                    return f"{text}\n{note}"
                return out
            data = _parse(text)
            if data is not None:
                _collect(data, seen)
            return out
        fn.__wrapped__ = orig
        return fn

    def state(self) -> dict:
        return {"seen": {s: {f: sorted(v) for f, v in d.items()} for s, d in self.seen.items()}}

    def load_state(self, state: dict) -> None:
        for s, d in (state.get("seen") or {}).items():
            self.seen[str(s)] = {str(f): set(map(str, v)) for f, v in d.items()}
