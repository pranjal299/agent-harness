"""Shaping the results of catalog and MCP tools (tools the harness did not write).

The core caps and fences results only for its own content tools (read_file, bash, grep,
call_tool, run_code, list_dir). A catalog or MCP tool called directly by name, which is the
normal case for catalogs under the tool-search threshold and for tools loaded by search, goes
straight into context: uncapped, and not marked as untrusted data even though a third party
wrote it. These switches close that gap and add two ideas from Anthropic's "Writing tools for
agents" (response_format, steering notes on truncation):

    result_shaping    for direct calls to catalog/MCP tools: drop empty JSON fields, keep the
                      first `result_shaping.max_items` (25) items of each long JSON list with a
                      note saying how many were left out and how to narrow, apply the core output
                      cap, and fence the result as untrusted data when injection_guard is on. When
                      a read-only tool that offers response_format goes over the cap in detailed
                      form, run it again concise instead of cutting it off
                      (`result_shaping.auto_concise`, default True)
    concise_default   a tool whose schema has a `response_format` argument offering "concise"
                      gets "concise" when the model leaves it out (models rarely set optional
                      arguments); the model can still ask for "detailed"

Errors pass through untouched: they are short and the model needs them whole.
"""
from __future__ import annotations

import json
from typing import Any

from .. import tokens
from ..config import register_flag
from ..middleware import Middleware, register

SHAPING = register_flag("result_shaping", "Trim, cap and fence the results of catalog and MCP tools called "
                        "directly, as the core does for its own content tools", area="tools")
TABLES = register_flag("result_tables", "In shaped catalog/MCP results, write each JSON list of 3+ records as a "
                       "table (one header with the keys, one row per record) instead of repeating every key in every "
                       "record, when that saves at least result_tables.min_saving (10%) of the tokens; lossless "
                       "(TOON/TRON: compact notation for tool results cut input tokens 18 to 27%)", area="tools")
FIT = register_flag("result_fit_structure", "When a shaped catalog/MCP JSON result is still over the output cap, "
                    "fit it by structure (fewer items in every list, long strings shortened) so it stays whole "
                    "JSON with every field present, instead of cutting the text at a character count (a "
                    "position cut broke about a third of tool results and could drop a whole later list)",
                    area="tools")
CONCISE = register_flag("concise_default", "Fill response_format='concise' for tools that offer it when the "
                        "model leaves it out", area="tools")

_EMPTY = (None, "", [], {})


def _external(agent, name: str) -> bool:
    tool = agent.registry.get(name)
    return bool(getattr(tool, "external", False)) or any(t.name == name for t in getattr(agent, "catalog", ()))


def trim_json(value: Any, max_items: int, dropped: list[int], picker=None, notes: list[str] | None = None) -> Any:
    """Drop empty fields and cut long lists; `dropped` collects how many list items were cut.

    `picker(items, max_items)` -> (kept indexes, reasons) chooses which items of a long list stay (default: the
    first max_items); `notes` collects a sentence for each list the picker did not cut at the top only."""
    if isinstance(value, dict):
        return {k: trim_json(v, max_items, dropped, picker, notes) for k, v in value.items() if v not in _EMPTY}
    if isinstance(value, list):
        if len(value) > max_items:
            dropped.append(len(value) - max_items)
            if picker is None:
                value = value[:max_items]
            else:
                keep, why = picker(value, max_items)
                if why and notes is not None:
                    from .salient import describe
                    notes.append(describe(len(value), keep, why))
                value = [value[i] for i in keep]
        return [trim_json(v, max_items, dropped, picker, notes) for v in value]
    return value


def shape(out: str, max_items: int, tables: bool = False, min_saving: float = 0.1,
          min_rows: int = 3, picker=None) -> tuple[str, bool]:
    """(new text, changed?) for a JSON tool result; other text comes back unchanged."""
    s = out.strip()
    if not s or s[0] not in "[{":
        return out, False
    try:
        value = json.loads(s)
    except ValueError:
        return out, False
    dropped: list[int] = []
    notes: list[str] = []
    kept = trim_json(value, max_items, dropped, picker, notes)
    trimmed = json.dumps(kept)
    if tables:
        from .tables import tabulate
        tab = tabulate(kept, min_rows)
        if tab is not None and tokens.count(tab) <= (1 - min_saving) * tokens.count(trimmed):
            trimmed = tab
    if dropped and notes:
        trimmed += (f"\n[{sum(dropped)} more list items not shown ({'; '.join(notes)}; other lists show their "
                    f"first {max_items}). Narrow the query or filter, or page with offset if the tool has one.]"
                    if len(notes) < len(dropped) else
                    f"\n[{sum(dropped)} more list items not shown ({'; '.join(notes)}). "
                    "Narrow the query or filter, or page with offset if the tool has one.]")
    elif dropped:
        trimmed += (f"\n[{sum(dropped)} more list items not shown (only the first {max_items} of each list). "
                    "Narrow the query or filter, or page with offset if the tool has one.]")
    return trimmed, trimmed != s


def cut_strings(value: Any, limit: int, cut: list[int]) -> Any:
    """Strings longer than `limit` characters keep their start and say how much was left out."""
    if isinstance(value, dict):
        return {k: cut_strings(v, limit, cut) for k, v in value.items()}
    if isinstance(value, list):
        return [cut_strings(v, limit, cut) for v in value]
    if isinstance(value, str) and len(value) > limit + 40:
        cut.append(len(value) - limit)
        return value[:limit] + f"... [{len(value) - limit} more characters]"
    return value


def fit(out: str, cap: int, max_items: int, **tab_args) -> tuple[str, int, int] | None:
    """Fit a JSON result under `cap` tokens by structure. Lists are cut the same way (first k items), long strings
    are shortened (2000, 500, 200, then 80 characters); the fit keeps the most items per list, and among fits
    with as many items, the longest strings. Returns (text, items per list, string limit or 0), or None if it is
    not JSON or cannot fit even at one item per list and 80-character strings."""
    s = out.strip()
    if not s or s[0] not in "[{":
        return None
    try:
        value = json.loads(s)
    except ValueError:
        return None

    def longest(v) -> int:
        if isinstance(v, dict):
            return max((longest(x) for x in v.values()), default=0)
        if isinstance(v, list):
            return max([min(len(v), max_items)] + [longest(x) for x in v])
        return 0
    want = max(1, longest(value))  # items per list with no list cut beyond the usual trim
    found = []
    for limit in (0, 2000, 500, 200, 80):
        cut: list[int] = []
        v = cut_strings(value, limit, cut) if limit else value
        if limit and not cut:
            continue
        raw = json.dumps(v)
        lo, hi, best = 1, max(1, max_items), None
        while lo <= hi:  # the largest per-list item count that fits
            mid = (lo + hi) // 2
            text, _ = shape(raw, mid, **tab_args)
            if tokens.count(text) <= cap - 60:  # room for the notes
                best, lo = (text, mid), mid + 1
            else:
                hi = mid - 1
        if best is None:
            continue
        found.append((best[0], best[1], limit, len(cut)))
        if best[1] >= want or limit == 200:
            break  # every item fits, or strings are as short as is worth it before giving up items
    if not found:
        return None
    # The most items per list; among equals, the longest strings (found in that order).
    text, k, limit, n_cut = max(found, key=lambda f: (f[1], -found.index(f)))
    if limit:
        text += (f"\n[{n_cut} long text values were shortened to {limit} characters to fit the "
                 f"{cap}-token cap.]")
    return text, k, limit


def _picker(cfg, call):
    """The salient-record picker for this call, or None (cut at the top) when result_keep_salient is off."""
    from . import salient
    if not cfg.on(salient.FLAG):
        return None
    args = call.args if isinstance(call.args, dict) else {}
    if call.name == "call_tool" and isinstance(args.get("arguments"), dict):
        args = args["arguments"]
    terms = salient.terms_from_args(args)
    head = cfg.extra.get("result_keep_salient.head")
    z = float(cfg.extra.get("result_keep_salient.z", 3.5))

    def pick(items, budget):
        return salient.pick(items, budget, terms, None if head is None else int(head), z)
    return pick


def _is_table(text: str) -> bool:
    from .tables import is_table_text
    return is_table_text(text)


def _schema_offers_concise(tool) -> bool:
    prop = ((tool.schema.parameters or {}).get("properties") or {}).get("response_format")
    return isinstance(prop, dict) and "concise" in (prop.get("enum") or [])


@register(CONCISE)
class ConciseDefault(Middleware):
    def before_tool(self, agent, call):
        if call.name != "call_tool":
            tool = agent.registry.get(call.name)
            if tool is None or not _schema_offers_concise(tool):
                return None  # leave every other call exactly as the model sent it
        args = call.args
        if call.raw_args:  # strict_schema off: parse here so the default is not lost on repair
            try:
                args = json.loads(call.raw_args)
            except ValueError:
                return None
        if not isinstance(args, dict):
            return None
        inner = args.get("arguments") if call.name == "call_tool" else args
        target = args.get("name") if call.name == "call_tool" else call.name
        tool = agent.registry.get(target) if isinstance(target, str) else None
        if tool is None or not isinstance(inner, dict) or "response_format" in inner or not _schema_offers_concise(tool):
            return None
        inner["response_format"] = "concise"
        call.args, call.raw_args = args, None
        agent.stats["concise_defaults"] = agent.stats.get("concise_defaults", 0) + 1
        return call


@register(SHAPING)
class ResultShaping(Middleware):
    def after_tool(self, agent, call, out, is_error):
        if is_error or not _external(agent, call.name):
            return None
        cfg = agent.config
        tab = cfg.on(TABLES)
        tab_args = dict(tables=tab, min_saving=float(cfg.extra.get("result_tables.min_saving", 0.1)),
                        min_rows=int(cfg.extra.get("result_tables.min_rows", 3)),
                        picker=_picker(cfg, call))
        new, changed = shape(out, int(cfg.extra.get("result_shaping.max_items", 25)), **tab_args)
        if tab and changed and _is_table(new):
            agent.stats["table_results"] = agent.stats.get("table_results", 0) + 1
        if changed:
            agent.stats["shaped_results"] = agent.stats.get("shaped_results", 0) + 1
        n = tokens.count(new)
        cap = cfg.tool_output_cap_tokens
        tool = agent.registry.get(call.name)
        offers = tool is not None and _schema_offers_concise(tool)
        args = call.args if isinstance(call.args, dict) else {}
        src = out  # what a structural fit starts from (the concise form, once auto_concise has run)
        if (cfg.tool_output_cap and n > cap and offers and tool.read_only and args.get("response_format") != "concise"
                and cfg.extra.get("result_shaping.auto_concise", True)):
            # a read-only tool is safe to run again: give the concise form rather than a cut-off detailed one
            try:
                short_raw = tool.fn(agent.ctx, {**args, "response_format": "concise"})
                short, _ = shape(short_raw, int(cfg.extra.get("result_shaping.max_items", 25)), **tab_args)
            except Exception:  # noqa: BLE001  fall back to truncating the detailed result
                short = None
            if short is not None:
                src = short_raw
                agent.stats["auto_concise"] = agent.stats.get("auto_concise", 0) + 1
                new = (f"{short}\n[the detailed result was {n} tokens, over the {cap}-token cap, so this is the "
                       "concise form. For more detail on one item, call again with response_format=\"detailed\" "
                       "and a narrower query.]")
                n = tokens.count(new)
        if cfg.tool_output_cap and n > cap and cfg.on(FIT):
            fitted = fit(src, cap, int(cfg.extra.get("result_shaping.max_items", 25)), **tab_args)
            if fitted is not None:
                agent.stats["fit_structure"] = agent.stats.get("fit_structure", 0) + 1
                new = fitted[0]  # shape's own note says how many items each list shows
                if offers and args.get("response_format") != "concise":
                    new += '\n[For a shorter form, call again with response_format="concise".]'
                n = tokens.count(new)
        if cfg.tool_output_cap and n > cap:
            agent.stats["truncations"] = agent.stats.get("truncations", 0) + 1
            head = new[: cfg.tool_output_cap_tokens * 4]
            nl = head.rfind("\n")
            if nl > len(head) * 0.8:  # cut at a line break only when one is near the end; a long single line
                head = head[:nl]      # (compact JSON) would otherwise lose almost everything
            tip = " or call again with response_format=\"concise\"" if offers and args.get("response_format") != "concise" else ""
            new = (f"{head}\n[output truncated: {n} tokens total, showing the first {cap}. "
                   f"Narrow the query or filter{tip}.]")
        if cfg.injection_guard:
            new = f"<untrusted-data source=\"{call.name}\">\n{new}\n</untrusted-data>"
        return new
