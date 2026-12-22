"""Bench for result_scope_line (tools round 123): a page of a larger set is not answered as the whole set.

Each scenario is a simulated list service with a full dataset of records (id rNNN, an "amount") and one paging
style (cursor + total, Elasticsearch hits.total, Link-style next, a bare list cut at the requested limit, GitHub
incomplete_results, OData nextLink, DRF count/next...). Some scenarios are complete answers. A simulated agent asks
two questions of the whole set, how many records there are and which has the largest amount, after one list call:

  literal agent         answers from the rows it can see
  careful agent (off)   also reads paging fields itself: pages on while a next cursor/link or has_more shows,
                        uses a visible total for the count, and hedges when a bound or incomplete flag shows
  careful + the line    the careful agent, and also pages on (with page size 25 so no rows are hidden) when the line says more pages exist or
                        exactly the limit came back; uses the reported total and hedges when it is a bound or estimate

A count is right when it equals the true count, or, where the service can only bound it, when the answer is hedged
("at least"/"about"). A largest-amount answer is right when it names the true largest record; where the set can't be
paged (bound only), a hedged answer counts as right. Lines on complete answers are false lines.
The held-out set (other paging styles, some the module's field lists don't name) was written before the first run and
run once.

    PYTHONPATH=. python3 -m harness.tools.bench.scope_line
"""
from __future__ import annotations

import json
import re
import shutil
import tempfile


def _dataset(n: int, seed: int) -> list[dict]:
    return [{"id": f"r{i:03d}", "amount": (i * 37 + seed * 11) % 997, "state": "open"} for i in range(n)]


def _page(style: str, data: list[dict], args: dict, page: int) -> str:
    start = int(args.get("cursor") or args.get("page_token") or 0)
    size = int(args.get("limit") or page)
    chunk = data[start:start + size]
    nxt = start + size if start + size < len(data) else None
    if style == "cursor_total":
        return json.dumps({"orders": chunk, "has_more": nxt is not None, "next_cursor": str(nxt) if nxt else "",
                           "total_count": len(data)})
    if style == "es_gte":
        return json.dumps({"took": 3, "hits": {"total": {"value": 10000, "relation": "gte"}, "hits": data[:size]}})
    if style == "bare_limit":  # a plain list; limit and an offset-like cursor, nothing says whether more exist
        return json.dumps(chunk)
    if style == "gh_incomplete":
        return json.dumps({"total_count": 5000, "incomplete_results": True, "items": data[:size]})
    if style == "links_next":
        return json.dumps({"data": chunk, "links": {"next": f"/orders?cursor={nxt}" if nxt else None}})
    if style == "complete_flag":
        return json.dumps({"orders": data, "has_more": False})
    if style == "complete_total":
        return json.dumps({"items": data, "total_count": len(data)})
    # held-out styles
    if style == "drf":
        return json.dumps({"count": len(data), "next": f"https://api.example/x?page={nxt}" if nxt else None,
                           "previous": None, "results": chunk})
    if style == "odata":
        d = {"value": chunk}
        if nxt:
            d["@odata.nextLink"] = f"https://graph.example/v1/items?$skiptoken={nxt}"
        return json.dumps(d)
    if style == "page_info":
        return json.dumps({"items": chunk, "page_info": {"has_next_page": nxt is not None, "end_cursor": str(nxt or "")}})
    if style == "slack":
        return json.dumps({"ok": True, "messages": chunk, "response_metadata": {"next_cursor": str(nxt) if nxt else ""}})
    if style == "stripe":
        return json.dumps({"object": "list", "data": chunk, "has_more": nxt is not None, "url": "/v1/charges"})
    if style == "jira":
        return json.dumps({"startAt": start, "maxResults": size, "total": len(data), "issues": chunk})
    if style == "meta_pages":
        return json.dumps({"records": chunk, "meta": {"pagination": {"page": start // size + 1,
                           "total_pages": -(-len(data) // size), "per_page": size}}})
    if style == "laravel":
        last = -(-len(data) // size)
        return json.dumps({"current_page": start // size + 1, "data": chunk, "last_page": last, "per_page": size,
                           "total": len(data), "next_page_url": f"https://app.example/api/x?page={start // size + 2}"
                           if nxt else None})
    if style == "spring":
        return json.dumps({"content": chunk, "totalElements": len(data), "totalPages": -(-len(data) // size),
                           "number": start // size, "size": size, "last": nxt is None, "first": start == 0})
    if style == "graphql":
        return json.dumps({"data": {"orders": {"edges": [{"cursor": r["id"], "node": r} for r in chunk],
                                               "pageInfo": {"hasNextPage": nxt is not None,
                                                            "endCursor": str(nxt or "")}}}})
    if style == "odata_count":
        d = {"@odata.count": len(data), "value": chunk}
        if nxt:
            d["@odata.nextLink"] = f"https://svc.example/odata/Items?$skip={nxt}"
        return json.dumps(d)
    if style == "complete_limit_total":
        return json.dumps({"items": data, "total": len(data), "limit": len(data)})
    raise ValueError(style)


DEV = [
    {"name": "cursor + total, page 30 (harness shows 25)", "style": "cursor_total", "n": 137, "page": 30},
    {"name": "Elasticsearch total gte", "style": "es_gte", "n": 12000, "page": 10, "bound": True},
    {"name": "bare list cut at limit 50", "style": "bare_limit", "n": 80, "page": 50, "limit_arg": True},
    {"name": "GitHub incomplete_results", "style": "gh_incomplete", "n": 5000, "page": 10, "bound": True},
    {"name": "links.next", "style": "links_next", "n": 60, "page": 20},
    {"name": "complete, has_more false", "style": "complete_flag", "n": 12, "page": 12},
    {"name": "complete, total equals list", "style": "complete_total", "n": 8, "page": 8},
]
# Written after held-out 1's first run (which missed Slack's response_metadata) and before the fixes were run; run once.
HELD_OUT_2 = [
    {"name": "Stripe-style has_more, no total", "style": "stripe", "n": 64, "page": 10},
    {"name": "Jira startAt/maxResults/total", "style": "jira", "n": 230, "page": 50},
    {"name": "nested meta.pagination.total_pages", "style": "meta_pages", "n": 88, "page": 20},
    {"name": "bare list at limit 20", "style": "bare_limit", "n": 33, "page": 20, "limit_arg": True},
    {"name": "Stripe-style complete", "style": "stripe", "n": 7, "page": 10},
    {"name": "Jira complete (total = returned)", "style": "jira", "n": 12, "page": 50},
]
# Written before round 125's changes were run (page-number styles, deeper nesting); run once.
HELD_OUT_3 = [
    {"name": "Laravel current_page/last_page/total", "style": "laravel", "n": 75, "page": 15},
    {"name": "Spring totalElements/totalPages/last", "style": "spring", "n": 120, "page": 20},
    {"name": "GraphQL edges + pageInfo", "style": "graphql", "n": 40, "page": 10},
    {"name": "OData @odata.count + nextLink", "style": "odata_count", "n": 150, "page": 25},
    {"name": "Spring complete (one page)", "style": "spring", "n": 9, "page": 20},
    {"name": "GraphQL complete", "style": "graphql", "n": 6, "page": 10},
]
HELD_OUT = [
    {"name": "DRF count + next", "style": "drf", "n": 95, "page": 20},
    {"name": "DRF complete (next null)", "style": "drf", "n": 18, "page": 20},
    {"name": "OData nextLink", "style": "odata", "n": 45, "page": 15},
    {"name": "page_info.has_next_page", "style": "page_info", "n": 70, "page": 25},
    {"name": "Slack response_metadata.next_cursor", "style": "slack", "n": 50, "page": 20},
    {"name": "bare list under the limit", "style": "bare_limit_small", "n": 37, "page": 100, "limit_arg": True},
    {"name": "complete, total = limit = list", "style": "complete_limit_total", "n": 30, "page": 30},
]


def _visible(out: str) -> set[str]:
    return set(re.findall(r"\br\d{3}\b", out.split("[harness] Scope:")[0]))


def run(sc, arm: str) -> dict:
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    from ...types import ToolCall, ToolSchema
    from ..base import Tool
    style = "bare_limit" if sc["style"] == "bare_limit_small" else sc["style"]
    data = _dataset(sc["n"], len(sc["name"]))
    props = {"limit": {"type": "integer"}, "cursor": {"type": "string"}}
    t = Tool(ToolSchema("shop__list", "List records.", {"type": "object", "properties": props}),
             lambda c, a: _page(style, data, a, sc["page"]), read_only=True)
    t.external = True
    cfg = HarnessConfig.full() if arm == "line" else HarnessConfig.full().without("result_scope_line")
    ws = tempfile.mkdtemp()
    try:
        a = Agent(ScriptedModel([]), ws, cfg, catalog=[t])
        for m in a.middleware:
            m.on_start(a)
        first_args = {"limit": sc["page"]} if sc.get("limit_arg") else {}
        _, out, _ = a._execute_call(ToolCall("c0", "shop__list", first_args))
        out = str(out)
        seen = _visible(out)
        line = "[harness] Scope:" in out
        raw = out.split("[harness] Scope:")[0]
        count = max_id = None
        hedged = False
        page_on = False
        if arm in ("careful", "line"):
            m = re.search(r'"(?:total_count|total|count)": (\d+)', raw)
            if m and int(m.group(1)) > len(seen):
                count = int(m.group(1))
            hedged = bool(re.search(r'"relation": "gte"|"incomplete_results": true', raw))
            page_on = bool(re.search(r'"has_more": true|"next(?:_cursor)?": "[^"]+"|"next": "/|nextLink|"has_next_page": '
                                     r'true', raw)) and not hedged
        if arm == "line" and line:  # the careful agent, plus what the line says
            m = re.search(r"reports (at least |about )?(\d+) in all", out)
            if m:
                count = int(m.group(2))
            hedged = hedged or bool(re.search(r"lower bound|estimate|incomplete|reports (at least|about)", out))
            page_on = page_on or (("more pages" in out or "may be more" in out) and not hedged)
        if page_on:  # page on with 25 per page from the start, following the service's next position
            seen = set()
            cur, calls = 0, 0
            while cur is not None and calls < 50:
                calls += 1
                args = {"limit": 25, "cursor": str(cur)}
                _, o, _ = a._execute_call(ToolCall(f"p{calls}", "shop__list", args))
                got = _visible(str(o))
                seen |= got
                cur = None if not got or len(got) < 25 else cur + 25
            count = len(seen)
        if count is None:
            count = len(seen)
        rows = [r for r in data if r["id"] in seen]
        max_id = max(rows, key=lambda r: r["amount"])["id"] if rows else None
        true_max = max(data, key=lambda r: r["amount"])["id"]
        bound = sc.get("bound", False)
        return {"count_ok": (hedged if bound else count == len(data)),
                "max_ok": (hedged if bound else max_id == true_max),
                "line": line, "complete": sc["n"] <= sc["page"] and not bound, "calls": a.stats.get("tool_calls", 0)}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> None:
    for label, spec in (("dev", DEV), ("held-out 1", HELD_OUT), ("held-out 2", HELD_OUT_2),
                        ("held-out 3 (run once)", HELD_OUT_3)):
        partial = [s for s in spec if not (s["n"] <= s["page"] and not s.get("bound"))]
        print(f"{label}: {len(spec)} services ({len(partial)} give part of the data), 2 questions each")
        for arm in ("literal", "careful", "line"):
            rs = [run(s, arm) for s in spec]
            right = sum(r["count_ok"] + r["max_ok"] for r in rs)
            false_lines = sum(r["line"] and r["complete"] for r in rs)
            missed = sum((not r["line"]) and not r["complete"] for r in rs) if arm == "line" else None
            print(f"  {arm:8s} right answers {right}/{2 * len(rs)}" + (f", lines on complete results {false_lines}, "
                  f"partial results with no line {missed}" if arm == "line" else ""))


if __name__ == "__main__":
    main()
