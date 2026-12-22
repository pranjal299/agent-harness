"""One line saying how much of the data a list result covers (flag result_scope_line, tools round 123).

A search or list tool answers with one page: 30 orders, has_more true, total_count 137. The harness may then show
only the first 25 of those 30. The model sees 25 rows, two paging fields among other fields and a harness note about
5 hidden rows, and answers "there are 30 open orders" or "no order from zed above $500" as if the view were the whole
set. "Agents don't paginate" is a common production finding (ideas log), and a study of one production archive
search system (2610.32110, ideas log) found that when a result states its own scope (what was searched, truncated or
true total, estimated or confirmed) overclaims fell from 100% to 8% and completeness claims from 62% to 0% (bundled
with behaviour instructions, one system).

For a read-only outside tool (MCP or catalog), the raw result is read for its scope before the harness shapes it:
the length of its record list, a total the service gives (total, total_count, totalCount, total_results, count
beside paging fields, hits.total.value), whether that total is a lower bound or estimate (relation "gte",
incomplete_results, approximate/estimated), whether more pages exist (has_more, a non-empty next cursor/token/link,
total above the list length), and whether exactly the requested limit came back with nothing saying it is the
end. After shaping, the harness's own cut is read from its note. When the view is partial, one line follows the
result:

    [harness] Scope: you see 25 of the 30 records this call returned; the service reports 137 in all, with more
    pages. Counts, "none", "all", "only" and largest/smallest answers from this view cover these 25 records only:
    page on, or use a filter or count query, before answering for the whole set.

Nothing is added when the service's list is complete (the harness's own cut already has its note there), when it has no paging signal or a total equal to the list, or when the result has no single record list. The line holds only numbers and fixed words, never text from the result.
"""
from __future__ import annotations

import json
import re
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from .base import registry_unchanged

FLAG = register_flag("result_scope_line", "After a list result that is only part of the data (a page of a larger "
                     "total, more pages, or rows the harness did not show), say how much is in view", area="tools")

_TOTAL = ("total", "total_count", "totalcount", "total_results", "totalresults", "total_items", "totalitems",
          "total_hits", "totalhits", "totalsize", "total_size", "found", "num_found", "numfound", "totalelements",
          "total_elements", "@odata.count", "odata.count", "total_records", "totalrecords", "record_count")
_PAGES = ("total_pages", "totalpages", "last_page", "lastpage", "page_count", "pagecount", "num_pages", "numpages")
_PAGE_NO = ("page", "current_page", "currentpage", "page_number", "pagenumber")  # 1-based; Spring "number" is 0-based
_COUNT = ("count", "result_count", "n_results", "num_results")
_MORE_BOOL = ("has_more", "hasmore", "has_next", "hasnext", "has_next_page", "hasnextpage", "more", "truncated",
              "is_truncated", "istruncated", "more_available")
_NEXT = ("next_page_url", "nextpageurl", "next_cursor", "nextcursor", "next_page_token", "nextpagetoken", "next_token", "nexttoken", "cursor_next",
         "next", "next_page", "nextpage", "next_url", "nextlink", "next_link", "@odata.nextlink", "continuation",
         "continuation_token", "continuationtoken", "after", "end_cursor", "endcursor", "next_offset", "marker",
         "next_marker", "nextmarker")
_LIMIT_ARGS = ("limit", "per_page", "perpage", "page_size", "pagesize", "max_results", "maxresults", "top", "first",
               "size", "count", "n", "max")
_CUT = re.compile(r"\[(\d+) more list items not shown")


def _is_records(v) -> bool:
    return isinstance(v, list) and bool(v) and all(isinstance(x, dict) for x in v[:5])


def _record_lists(obj: dict, depth: int = 0) -> list[list]:
    """The record lists of a result: top level, else inside wrapper objects up to three levels down (GraphQL
    data.orders.edges, Elasticsearch hits.hits). Lists inside records are not looked at."""
    top = [v for v in obj.values() if _is_records(v)]
    if top or depth >= 3:
        return top
    out: list[list] = []
    for v in obj.values():
        if isinstance(v, dict):
            out += _record_lists(v, depth + 1)
    return out


def _fields(obj: dict, records: list, depth: int = 0) -> dict:
    """Paging-relevant fields of the result outside the record list, shallowest first, up to three levels down."""
    out: dict = {}
    nested: list[dict] = []
    for k, v in obj.items():
        if v is records:
            continue
        if isinstance(v, dict) and not ("value" in v and len(v) <= 2) and not ("href" in v or "url" in v):
            nested.append(v)
        else:
            out.setdefault(k, v)
    if depth < 3:
        for d in nested:
            for k, v in _fields(d, records, depth + 1).items():
                out.setdefault(k, v)
    return out


def scope(text: str, args: dict[str, Any]) -> dict[str, Any] | None:
    """Scope facts of a raw result: n (records returned), total, bound ("at least"/"about"), more, at_limit."""
    try:
        obj = json.loads(text)
    except (ValueError, TypeError):
        return None
    if isinstance(obj, list):
        if not obj or not all(isinstance(x, dict) for x in obj[:5]):
            return None
        n, holder = len(obj), {}
    elif isinstance(obj, dict):
        found = _record_lists(obj)
        if len(found) != 1:
            return None
        n = len(found[0])
        holder = _fields(obj, found[0])
    else:
        return None
    low = {str(k).lower(): v for k, v in holder.items()}
    total, bound = None, ""
    for k in _TOTAL:
        v = low.get(k)
        if isinstance(v, dict) and isinstance(v.get("value"), int):  # {"value": 10000, "relation": "gte"}
            total = v["value"]
            bound = "at least" if str(v.get("relation", "")).lower() == "gte" else ""
            break
        if isinstance(v, int) and not isinstance(v, bool):
            total = v
            break
    more = False
    for k in _MORE_BOOL:
        if low.get(k) is True:
            more = True
    for k in _NEXT:
        v = low.get(k)
        if isinstance(v, (str, int)) and not isinstance(v, bool) and str(v).strip() not in ("", "0", "null", "None"):
            more = True
        elif isinstance(v, dict) and (v.get("href") or v.get("url")):
            more = True
    if low.get("last") is False or low.get("is_last") is False or low.get("islastpage") is False:
        more = True
    pages = next((low[k] for k in _PAGES if isinstance(low.get(k), int) and not isinstance(low.get(k), bool)), None)
    if pages is not None:
        page = next((low[k] for k in _PAGE_NO if isinstance(low.get(k), int) and not isinstance(low.get(k), bool)),
                    None)
        if page is None and isinstance(low.get("number"), int) and "totalpages" in low:
            page = low["number"] + 1
        if (page is not None and page < pages) or (page is None and pages > 1):
            more = True
    if total is None:
        for k in _COUNT:
            v = low.get(k)
            if isinstance(v, int) and not isinstance(v, bool) and v > n:
                total = v
    if low.get("incomplete_results") is True:
        bound = bound or "about"
    for k in ("approximate", "estimated", "is_estimate", "total_is_estimate"):
        if low.get(k) is True:
            bound = bound or "about"
    if total is not None and total > n:
        more = True
    lim = None
    for k, v in (args or {}).items():
        if str(k).lower() in _LIMIT_ARGS and isinstance(v, int) and not isinstance(v, bool):
            lim = v
    explicit_end = (any(low.get(k) is False for k in _MORE_BOOL) or (total is not None and total <= n)
                    or low.get("last") is True)
    at_limit = lim is not None and n == lim and not more and not explicit_end
    if not more and not at_limit and not bound:
        return {"n": n, "partial": False}
    return {"n": n, "total": total, "bound": bound, "more": more, "at_limit": at_limit, "limit": lim, "partial": True}


@register(FLAG)
class ResultScopeLine(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.pending: dict[str, dict[str, Any]] = {}

    def on_start(self, agent) -> None:
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)
        return None

    def _wrap_all(self, agent) -> None:
        if registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_scope_owner", None) is self or not t.read_only:
                continue
            if getattr(t, "external", False) or t.deferred or getattr(t, "mcp_client", None) is not None:
                t._scope_owner = self
                t.fn = self._wrap(t.name, t.fn)

    @staticmethod
    def _key(name: str, args: dict) -> str:
        return name + ":" + json.dumps(args or {}, sort_keys=True, default=str)

    def _wrap(self, name, orig):
        def fn(ctx, args):
            out = orig(ctx, args)
            text = out if isinstance(out, str) else json.dumps(out, default=str) if isinstance(out, (dict, list)) \
                else None
            s = scope(text, args or {}) if text else None
            if s is not None:
                self.pending[self._key(name, args)] = s
            return out
        fn.__wrapped__ = orig
        return fn

    def after_tool(self, agent, call, out, is_error):
        name, args = call.name, call.args
        if name == "call_tool" and isinstance(args.get("name"), str):
            name, args = args["name"], args.get("arguments") or {}
        s = self.pending.pop(self._key(name, args), None)
        if s is None or is_error:
            return None
        m = _CUT.search(out or "")
        hidden = int(m.group(1)) if m else 0
        shown = max(0, s["n"] - hidden)
        if not s["partial"]:  # complete from the service; a harness cut alone already has the shaping note
            return None
        parts = []
        if hidden:
            parts.append(f"you see {shown} of the {s['n']} records this call returned")
        else:
            parts.append(f"this call returned {s['n']} records")
        if s.get("partial"):
            if s.get("total") is not None and s["total"] > s["n"]:
                b = f"{s['bound']} " if s["bound"] else ""
                parts.append(f"the service reports {b}{s['total']} in all" + (", with more pages" if s["more"] else ""))
            elif s.get("total") is not None and s["bound"]:
                parts.append(f"the service says its total of {s['total']} is {'a lower bound' if s['bound'] == 'at least' else 'an estimate or incomplete'}")
            elif s["more"]:
                parts.append("the service says more pages exist")
            elif s["at_limit"]:
                parts.append(f"exactly the {s['limit']} you asked for came back and nothing says that is all, so there "
                             "may be more")
            elif s["bound"]:
                parts.append("the service says its results are incomplete")
        agent.stats["result_scope_line"] = agent.stats.get("result_scope_line", 0) + 1
        return (out + "\n[harness] Scope: " + "; ".join(parts) + ". Counts, \"none\", \"all\", \"only\" and "
                f"largest/smallest answers from this view cover these {shown} records only: page on, or use a filter "
                "or count query, before answering for the whole set.")
