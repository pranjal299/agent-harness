"""Notice when an outside tool's results change shape (flag result_shape_drift, tools round 120).

Schema pins (round 86) catch a tool whose parameters or description changed. The results can change without the
schema: a service update renames price to price_cents (and the value is now 100 times larger), turns an amount
from "12.50" into 1250, or drops a field. Nothing errors; the model reads the old name, gets nothing, or compares
numbers in two units. ToolBench-X (arXiv 2606.25819, in the ideas log) lists output drift among five recoverable
tool faults; naming the fault raised recovery 25.5 to 35.5 points over 5 models where 10 extra turns gave 3.5 to
11.5, and 48.6% of failures were the model carrying on as if nothing had changed.

For each outside tool (MCP or catalog) and each set of argument names it is called with, the harness keeps the
shape of its JSON results: the top-level keys, and the keys of the records in its lists, each with its value type
(text, number, true/false, list, object; null is ignored). Shapes are kept for the run and in
.harness/result-shapes.json for later runs. A new result is compared with the stored shape:

  * a key that was in every record of every earlier result (at least two records seen) is missing from every
    record of this one;
  * a key whose values were always one type now always has another (text to number, number to text, ...).

When either happens, one note follows the result: what is gone, what is new beside it (a likely rename), and what
changed type, and that values may now be in other units or meanings, so check before comparing them with earlier
ones. The stored shape is then replaced by the new one, so the note comes once per change. Results that are errors,
empty, or not JSON are skipped, and a call whose arguments choose fields (fields, select, include, expand,
projection, view, format) is not compared, since it asks for a different shape. Records of a kind not seen
before (a type, kind or object field with a new value) are not compared either. Optional keys, mixed record kinds
and new keys on their own never fire.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

from ..config import register_flag
from ..middleware import Middleware, register
from .base import registry_unchanged

FLAG = register_flag("result_shape_drift", "Remember each outside tool's result fields and value types (per run and "
                     "across runs); note when a field that was always there is gone or a field's type changes",
                     area="tools")

_SHAPE_ARGS = {"fields", "select", "include", "expand", "projection", "view", "format", "columns", "output",
               "response_format", "verbose", "detail"}
_LIST_SAMPLE = 200
_KIND = {"type", "kind", "object", "resource_type", "entity", "entity_type", "_type", "__typename", "record_type"}


def _type(v: Any) -> str | None:
    if v is None:
        return None
    if isinstance(v, bool):
        return "true/false"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, str):
        return "text"
    if isinstance(v, list):
        return "list"
    if isinstance(v, dict):
        return "object"
    return type(v).__name__


def shape(data: Any) -> dict[str, dict[str, Any]] | None:
    """{path: {"n": records seen, "present": records with the key, "types": [types]}} for top-level keys
    (path "key") and keys of records in top-level lists (path "list[].key"); None when nothing to compare."""
    groups: list[tuple[str, list[dict]]] = []
    if isinstance(data, dict):
        groups.append(("", [data]))
        for k, v in data.items():
            if isinstance(v, list) and v and all(isinstance(x, dict) for x in v[:_LIST_SAMPLE]):
                groups.append((f"{k}[].", v[:_LIST_SAMPLE]))
    elif isinstance(data, list) and data and all(isinstance(x, dict) for x in data[:_LIST_SAMPLE]):
        groups.append(("[].", data[:_LIST_SAMPLE]))
    if not groups:
        return None
    out: dict[str, dict[str, Any]] = {}
    for prefix, recs in groups:
        keys = {k for r in recs for k in r}
        for k in keys:
            if prefix == "" and isinstance(data, dict) and isinstance(data.get(k), list):
                continue  # the list itself is described by its records
            types = sorted({t for r in recs if k in r for t in [_type(r[k])] if t})
            out[prefix + k] = {"n": len(recs), "present": sum(1 for r in recs if k in r), "types": types}
            if k in _KIND:  # the kinds of record seen, so a result of another kind is not read as drift
                out[prefix + k]["vals"] = sorted({str(r[k]) for r in recs if isinstance(r.get(k), (str, int))})[:50]
        out.setdefault(f"{prefix}*", {"n": len(recs), "present": len(recs), "types": []})
    return out


def merge(old: dict, new: dict) -> dict:
    """Shape of all results seen so far: counts add up, types join."""
    out = {k: dict(v) for k, v in old.items()}
    groups_new = {p.rsplit("*", 1)[0]: v["n"] for p, v in new.items() if p.endswith("*")}
    groups_old = {p.rsplit("*", 1)[0]: v["n"] for p, v in old.items() if p.endswith("*")}
    for p, v in new.items():
        if p in out:
            out[p] = {"n": out[p]["n"] + v["n"], "present": out[p]["present"] + v["present"],
                      "types": sorted(set(out[p]["types"]) | set(v["types"]))}
            if "vals" in v or "vals" in old[p]:
                out[p]["vals"] = sorted(set(old[p].get("vals", [])) | set(v.get("vals", [])))[:50]
        else:  # a key first seen now was missing from every earlier record of its group
            prefix = p.rsplit(".", 1)[0] + "." if "." in p and not p.endswith("*") else p.rsplit("*", 1)[0]
            out[p] = {**v, "n": v["n"] + (0 if p.endswith("*") else groups_old.get(prefix, 0))}
    # keys absent from the new result: their group saw more records without them
    for p in out:
        if p not in new and not p.endswith("*"):
            prefix = p.rsplit(".", 1)[0] + "." if "." in p else ""
            if prefix in groups_new:
                out[p]["n"] += groups_new[prefix]
    return out


def compare(old: dict, new: dict) -> tuple[list[str], list[str], list[str]]:
    """(keys gone, keys new, type changes) between the stored shape and a new result's shape."""
    groups_new = {p.rsplit("*", 1)[0] for p in new if p.endswith("*")}
    # a group whose records are of a kind not seen before (type: "org" after "user") is another shape, not drift
    for p, v in new.items():
        if "vals" in v and p in old and set(v["vals"]) - set(old[p].get("vals", [])):
            groups_new.discard(p.rsplit(".", 1)[0] + "." if "." in p else "")
    gone, added, typed = [], [], []
    for p, v in old.items():
        if p.endswith("*"):
            continue
        prefix = p.rsplit(".", 1)[0] + "." if "." in p else ""
        if prefix not in groups_new:
            continue  # this result has no such list at all (empty or a different kind of result)
        always = v["present"] == v["n"] and v["n"] >= 2
        nv = new.get(p)
        if always and (nv is None or nv["present"] == 0):
            gone.append(p)
        elif nv and len(v["types"]) == 1 and len(nv["types"]) == 1 and v["types"] != nv["types"] \
                and v["present"] >= 2:
            typed.append(f"{p} was {v['types'][0]}, now {nv['types'][0]}")
    if gone:
        for p, v in new.items():
            if p.endswith("*") or p in old:
                continue
            prefix = p.rsplit(".", 1)[0] + "." if "." in p else ""
            if any(g.startswith(prefix) and g.count(".") == p.count(".") for g in gone):
                added.append(p)
    return gone, added, typed


class _Store:
    def __init__(self, path) -> None:
        self.path = path
        self.data: dict[str, dict] = {}
        try:
            self.data = json.loads(path.read_text())
        except (OSError, ValueError):
            self.data = {}

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = str(self.path) + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.data, f)
            os.replace(tmp, self.path)
        except OSError:
            pass


@register(FLAG)
class ResultShapeDrift(Middleware):
    def __init__(self, agent) -> None:
        super().__init__(agent)
        self.store: _Store | None = None

    def on_start(self, agent) -> None:
        self.store = _Store(agent.ctx.state_dir / "result-shapes.json")
        self._wrap_all(agent)

    def before_tool(self, agent, call):
        self._wrap_all(agent)
        return None

    def _external(self, agent, t) -> bool:
        return bool(getattr(t, "external", False) or getattr(t, "mcp_client", None) is not None
                    or any(c is t for c in getattr(agent, "catalog", ()) or ()))

    def _wrap_all(self, agent) -> None:
        if registry_unchanged(self, agent.registry):
            return
        for t in agent.registry.all():
            if getattr(t, "_shapedrift_owner", None) is self or not self._external(agent, t):
                continue
            t._shapedrift_owner = self
            t.fn = self._wrap(t, t.fn, agent)

    def _wrap(self, tool, orig, agent):
        def fn(ctx, args):
            out = orig(ctx, args)
            try:
                note = self._check(tool.name, args or {}, out)
            except Exception:  # never let bookkeeping break a call
                note = ""
            if note:
                agent.stats["result_shape_drift"] = agent.stats.get("result_shape_drift", 0) + 1
                text = out if isinstance(out, str) else json.dumps(out, default=str)
                return f"{text}\n{note}"
            return out
        fn.__wrapped__ = orig
        return fn

    def _check(self, name: str, args: dict, out: Any) -> str:
        if self.store is None or set(map(str.lower, args)) & _SHAPE_ARGS:
            return ""
        data = out
        if isinstance(out, str):
            s = out.strip()
            if not s or s[0] not in "[{":
                return ""
            try:
                data = json.loads(s)
            except ValueError:
                return ""
        if isinstance(data, dict) and set(data) <= {"error", "errors", "message", "code", "status"}:
            return ""
        new = shape(data)
        if not new:
            return ""
        key = name + "(" + ",".join(sorted(args)) + ")"
        old = self.store.data.get(key)
        if old is None:
            self.store.data[key] = new
            self.store.save()
            return ""
        gone, added, typed = compare(old, new)
        if not gone and not typed:
            self.store.data[key] = merge(old, new)
            self.store.save()
            return ""
        self.store.data[key] = new  # start again from the new shape, so the note comes once per change
        self.store.save()
        parts = []
        if gone:
            parts.append("no longer has " + ", ".join(g for g in gone[:6]))
        if added:
            parts.append("now has " + ", ".join(a for a in added[:6]))
        if typed:
            parts.append("; ".join(typed[:6]))
        return (f"[harness] {name} returned a differently shaped result than before: " + "; ".join(parts) +
                ". A field may have been renamed or changed units or meaning; check what the values mean before "
                "using them or comparing them with earlier results.")
