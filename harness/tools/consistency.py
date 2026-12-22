"""Results that are successful but wrong in a checkable way get one line saying so (`result_consistency_check`,
tools round 97).

An MCP or HTTP result can come back as a success and still be broken: cut off in the middle, not valid JSON,
about a different record than the one asked for, a different page or filter, a count that does not match
the list next to it, or missing a field the same tool always returned before. A study of tool-response
interruptions (Tongji / Shanghai AI Lab / NTU, ideas log Dec 21) injected nine such faults; untrained models
handled about half, and most failures happened before the model noticed anything was wrong. Timeouts, rate
limits and server errors already have their own handling here (error classes, transient retry, unflagged
errors); this covers the faults that arrive looking like data.

Checks, on the raw result of MCP and other external tools (before shaping or truncation by the harness):
- **not JSON**: text that starts with { or [ and does not parse; "ends before the JSON is complete" when
  the parser runs out of text, otherwise where it failed.
- **not what was asked**: a call argument whose name is also a field of the result (top level, inside an echo
  object such as meta, pagination, query or params (round 104), or each record of the one list in it) with a
  different value. Only identifier-like values are compared (numbers,
  booleans, strings up to 64 characters without spaces); strings match case-insensitively and when one is a
  prefix of the other at a date or path boundary ("2026-12-01" vs "2026-12-01T00:00:00Z"); aliases such as
  "me", "latest", "all" are skipped. For a list, the note fires only when no record matches.
- **count does not match**: a "count" (or num_results, n_results, result_count) next to exactly one list,
  with no paging field (has_more, next, next_cursor, cursor, offset, page, total_pages), that differs from
  the list's length.
- **field missing or changed type**: per tool and per set of argument names, the top-level fields of earlier
  object results are remembered; a field present in each of at least two earlier results and missing now,
  or whose type changed between number/string/list/object, is named, with any new fields beside it (a
  likely rename). Null counts as present.
The note is a line after the result; nothing is changed or turned into an error, since a strange result
can still be the right one. `result_consistency_check.tools` adds tools by glob.

`result_consistency_check.mode = "withhold"` (round 106, the lead's intake 33): for a read-only tool, a result
that is not valid JSON, not what was asked, or does not add up is not shown as data. The call is made once
more; if the second answer passes, it is used with a line saying the first was broken; if it is broken too,
the call returns an error naming the problem, so the model cannot read a cut-off or wrong-page answer as fact.
Missing or retyped fields stay notes. Tools that are not read-only always get the note (a second call could
repeat an effect, and withholding would hide that it ran). Stats consistency_retries, consistency_withheld.

Stats: consistency_notes, consistency_<kind>.
Bench: harness/tools/bench/result_consistency.py.
"""
from __future__ import annotations

import fnmatch
import json
import re

from ..config import register_flag
from ..middleware import Middleware, register
from .base import ToolError, registry_unchanged

FLAG = register_flag("result_consistency_check", "Add one line to an MCP or external tool result that is cut off or "
                     "not valid JSON, is about a different id/page/filter than the call asked for, has a count that "
                     "does not match its list, or is missing a field (or changed its type) that the same tool "
                     "returned in earlier results", area="tools")

ALIASES = {"me", "self", "current", "latest", "default", "auto", "now", "today", "any", "all", "*", "none", "null",
           "true", "false"}
COUNT_KEYS = ("count", "num_results", "n_results", "result_count", "returned")
PAGING = ("has_more", "hasMore", "next", "next_cursor", "nextCursor", "cursor", "offset", "page", "total_pages",
          "next_page", "nextPageToken", "next_page_token")
_FENCE = re.compile(r"^\s*<untrusted-data[^>]*>\s*\n?(.*?)\n?\s*</untrusted-data>\s*$", re.S)


def _body(text: str) -> str:
    m = _FENCE.match(text)
    body = m.group(1) if m else text
    return "\n".join(l for l in body.splitlines() if not l.startswith("[harness]")).strip()


def _ident(v) -> bool:
    if isinstance(v, bool) or isinstance(v, (int, float)):
        return True
    return isinstance(v, str) and 0 < len(v) <= 64 and not any(c.isspace() for c in v)


def _same(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return str(a).lower() == str(b).lower()
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    sa, sb = str(a).strip().lower(), str(b).strip().lower()
    if sa == sb:
        return True
    short, long_ = (sa, sb) if len(sa) < len(sb) else (sb, sa)
    return bool(short) and long_.startswith(short) and long_[len(short)] in "t /:._-+"


def json_problem(text: str) -> str | None:
    body = _body(text)
    if not body or body[0] not in "{[":
        return None
    try:
        json.loads(body)
        return None
    except json.JSONDecodeError as e:
        tail = body[e.pos:].strip()
        if e.pos >= len(body.rstrip()) - 1 or not tail or "Unterminated string" in e.msg:
            return f"it ends before the JSON is complete ({len(body)} characters, last ones {body[-24:]!r})"
        return f"it starts as JSON but is not valid JSON ({e.msg} at character {e.pos})"


def _records(obj) -> tuple[list | None, str | None]:
    lists = [(k, v) for k, v in obj.items() if isinstance(v, list)] if isinstance(obj, dict) else []
    if isinstance(obj, list):
        return obj, None
    if len(lists) == 1:
        return lists[0][1], lists[0][0]
    return None, None


ECHO_KEYS = ("meta", "_meta", "metadata", "pagination", "paging", "page_info", "pageInfo", "query", "params",
             "parameters", "request", "filters", "filter", "args", "arguments")


def _echo(obj, k: str):
    """(value, where) of key k at the top level of obj, or inside one of its echo objects (meta, pagination,
    query, ...: round 104), else (None, None)."""
    if not isinstance(obj, dict):
        return None, None
    if k in obj and _ident(obj[k]):
        return obj[k], k
    for e in ECHO_KEYS:
        sub = obj.get(e)
        if isinstance(sub, dict) and k in sub and _ident(sub[k]):
            return sub[k], f"{e}.{k}"
    return None, None


def arg_conflicts(args: dict, obj) -> list[str]:
    out = []
    if not isinstance(args, dict):
        return out
    for k, v in args.items():
        if not _ident(v) or str(v).strip().lower() in ALIASES:
            continue
        got, where = _echo(obj, k)
        if where is not None:
            if not _same(v, got):
                out.append(f"the call asked for {k}={json.dumps(v)} but the result has {where}={json.dumps(got)}")
            continue
        recs, where = _records(obj)
        if not recs:
            continue
        vals = [r[k] for r in recs if isinstance(r, dict) and k in r and _ident(r[k])]
        if len(vals) >= 1 and not any(_same(v, x) for x in vals):
            shown = sorted({json.dumps(x) for x in vals})[:3]
            out.append(f"the call asked for {k}={json.dumps(v)} but none of the {len(vals)} records"
                       f"{' in ' + where if where else ''} has it ({k} is {', '.join(shown)})")
    return out


def count_mismatch(obj) -> str | None:
    if not isinstance(obj, dict):
        return None
    meta = [obj] + [obj[e] for e in ECHO_KEYS if isinstance(obj.get(e), dict)]
    if any(p in m for m in meta for p in PAGING):
        return None
    for lk in ("links", "_links", "link"):  # JSON:API / HAL paging links mean count can be a total
        if isinstance(obj.get(lk), dict) and any(k in obj[lk] for k in ("next", "last", "prev")):
            return None
    recs, where = _records({k: v for k, v in obj.items() if k not in ECHO_KEYS})
    if recs is None or where is None:
        return None
    for m in meta:
        for ck in COUNT_KEYS:
            n = m.get(ck)
            if isinstance(n, int) and not isinstance(n, bool) and n != len(recs):
                label = ck if m is obj else next(e for e in ECHO_KEYS if obj.get(e) is m) + "." + ck
                return f"{label} is {n} but {where} has {len(recs)} entries"
    return None


def _why(notes: list[str]) -> str:
    parts = []
    for n in notes[:2]:
        body = n.split(": ", 1)[-1]
        first = body.split(". ", 1)[0].rstrip(".")  # first sentence only: the advice that follows is for notes
        # The reason goes into a harness error, outside the untrusted-data wrapper, so it quotes no server text:
        # parentheses (which hold the cut-off tail) go, and quoted values become a placeholder.
        first = re.sub(r"\s*\([^()]*\)", "", first)
        first = re.sub(r"'[^']*'|\"[^\"]*\"", "a value", first)
        parts.append(first[:160])
    return "; ".join(parts) or "no detail"


def _kind(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, (int, float)):
        return "number"
    return {str: "string", list: "list", dict: "object"}.get(type(v), "other")


@register(FLAG)
class ResultConsistency(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        g = agent.config.extra.get("result_consistency_check.tools") or ()
        self.globs = [g] if isinstance(g, str) else list(g)
        self.mode = agent.config.extra.get("result_consistency_check.mode", "note")
        if self.mode not in ("note", "withhold"):
            raise ValueError("result_consistency_check.mode must be 'note' or 'withhold'")
        self.seen: dict[tuple, list[dict[str, str]]] = {}
        self.pending: list[str] = []
        self.args: dict = {}
        self.name = ""

    def _applies(self, agent, name: str) -> bool:
        if any(fnmatch.fnmatchcase(name, g) for g in self.globs):
            return True
        if name in ("http_get", "web_fetch"):
            return True
        t = agent.registry.get(name)
        return t is not None and (getattr(t, "external", False) or getattr(t, "mcp_client", None) is not None)

    def on_start(self, agent) -> None:
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)
        self.pending, self.args, self.name = [], dict(call.args or {}), call.name
        return None

    def _wrap_all(self, agent) -> None:
        if registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_consistency_owner", None) is self or not self._applies(agent, t.name):
                continue
            t._consistency_owner = self
            t.fn = self._wrap(t.name, t.fn, agent)

    def _wrap(self, name, orig, agent):
        def fn(ctx, args):
            out = orig(ctx, args)
            try:
                if isinstance(out, str):
                    self.pending = self.check(agent, name, args, out)
            except Exception:  # noqa: BLE001 - a check must never break a result
                self.pending = []
            if self.mode == "withhold" and self._hard(self.pending) and self._read_only(agent, name):
                first = self.pending
                out2 = orig(ctx, args)  # one more try: a cut-off or wrong page is often a passing fault
                agent.stats["consistency_retries"] = agent.stats.get("consistency_retries", 0) + 1
                try:
                    again = self.check(agent, name, args, out2) if isinstance(out2, str) else []
                except Exception:  # noqa: BLE001
                    again = []
                if not self._hard(again):
                    self.pending = again + ["The first answer to this call was broken (" + _why(first) +
                                            "); this is the answer to a second, identical call."]
                    return out2
                agent.stats["consistency_withheld"] = agent.stats.get("consistency_withheld", 0) + 1
                self.pending = []
                raise ToolError(f"{name} returned a result that looks broken twice in a row, so it was withheld "
                                f"rather than shown as data: {_why(again)}.",
                                "Try other arguments or another tool, or tell the user this source is giving "
                                "broken answers. Do not fill in what the result should have said.")
            return out
        fn.__wrapped__ = orig
        return fn

    @staticmethod
    def _hard(notes: list[str]) -> bool:
        """Broken in a way a second look can't fix by reading: not JSON, not what was asked, or not adding up.
        A field missing or changing type is a softer signal and stays a note."""
        return any(n.startswith(("This result may be broken", "This result may not be what was asked",
                                 "This result does not add up")) for n in notes)

    @staticmethod
    def _read_only(agent, name: str) -> bool:
        t = agent.registry.get(name)
        return bool(t is not None and getattr(t, "read_only", False))

    def _bump(self, agent, kind: str) -> None:
        st = agent.stats
        st["consistency_notes"] = st.get("consistency_notes", 0) + 1
        st[f"consistency_{kind}"] = st.get(f"consistency_{kind}", 0) + 1

    def check(self, agent, name: str, args: dict, text: str) -> list[str]:
        notes = []
        why = json_problem(text)
        if why:
            self._bump(agent, "json")
            return [f"This result may be broken: {why}. Fields after the break are missing; do not fill them in."]
        body = _body(text)
        if not body or body[0] not in "{[":
            return notes
        obj = json.loads(body)
        for c in arg_conflicts(args, obj):
            self._bump(agent, "conflict")
            notes.append(f"This result may not be what was asked for: {c}.")
        c = count_mismatch(obj)
        if c:
            self._bump(agent, "count")
            notes.append(f"This result does not add up: {c}.")
        if isinstance(obj, dict):
            key = (name, tuple(sorted((args or {}).keys())))
            hist = self.seen.setdefault(key, [])
            if len(hist) >= 2:
                always = set.intersection(*(set(h) for h in hist))
                missing = sorted(k for k in always if k not in obj)
                changed = sorted(k for k in always if k in obj and obj[k] is not None and
                                 all(h[k] != "null" for h in hist) and len({h[k] for h in hist}) == 1 and
                                 _kind(obj[k]) != hist[-1][k])
                new = sorted(k for k in obj if not any(k in h for h in hist))
                if missing:
                    self._bump(agent, "missing")
                    notes.append(f"This result lacks {', '.join(missing)}, which every earlier result of this tool "
                                 f"had" + (f"; it has new field(s) {', '.join(new)} (renamed?)" if new else "") + ".")
                if changed:
                    self._bump(agent, "type")
                    notes.append("In this result " + ", ".join(f"{k} is a {_kind(obj[k])}, not a {hist[-1][k]} as "
                                                               "before" for k in changed) + ".")
            hist.append({k: _kind(v) for k, v in obj.items()})
            del hist[:-5]
        return notes

    def after_tool(self, agent, call, out, is_error):
        notes, self.pending = self.pending, []
        if not notes or is_error or not isinstance(out, str):
            return None
        return out + "\n" + "\n".join(f"[harness] {n}" for n in notes[:3])

    def state(self):
        return {"seen": [[list(k[0:1]) + list(k[1]), v] for k, v in self.seen.items()]}

    def load_state(self, data):
        self.seen = {(k[0], tuple(k[1:])): v for k, v in data.get("seen", [])}
