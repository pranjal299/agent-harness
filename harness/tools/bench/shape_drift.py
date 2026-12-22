"""Bench for result_shape_drift (tools round 120): results that change shape, and results that only vary.

Each scenario is a sequence of results one outside tool returns (same argument names unless stated). A drift
scenario has a change at a known call (a renamed, dropped or retyped field); the note should come at that call and
nowhere else. A benign scenario has only ordinary variety (optional fields, nulls, empty lists, mixed record kinds,
added fields, int vs float, pages of different sizes, a call that selects fields); no note should come. One drift
scenario per set spans two runs (a new agent over the same workspace). The held-out set was written before the
first run and run once.

    PYTHONPATH=. python3 -m harness.tools.bench.shape_drift
"""
from __future__ import annotations

import json
import shutil
import tempfile


def _recs(n, **f):
    return [{k: (v(i) if callable(v) else v) for k, v in f.items()} for i in range(n)]


# (name, [(args, result)], index of the call where the note should come, or None; restart before that call?)
DEV = [
    ("rename + units", [({}, {"items": _recs(3, id=lambda i: i, price=lambda i: f"{i}.50")}),
                        ({}, {"items": _recs(2, id=lambda i: i, price=lambda i: f"{i}.00")}),
                        ({}, {"items": _recs(2, id=lambda i: i, price_cents=lambda i: i * 100)})], 2, False),
    ("text to number", [({}, {"rows": _recs(3, sku="a", amount="12.50")}),
                        ({}, {"rows": _recs(3, sku="b", amount=1250)})], 1, False),
    ("field dropped", [({}, [{"id": 1, "email": "a@x"}, {"id": 2, "email": "b@x"}]),
                       ({}, [{"id": 3}, {"id": 4}])], 1, False),
    ("top-level key renamed", [({}, {"total": 5, "next": "c1", "data": []}), ({}, {"total": 7, "next": "c2", "data": []}),
                               ({}, {"total_count": 9, "next": "c3", "data": []})], 2, False),
    ("drift across runs", [({}, {"users": _recs(3, id=lambda i: i, name="n")}),
                           ({}, {"users": _recs(3, id=lambda i: i, full_name="n")})], 1, True),
]
DEV_BENIGN = [
    ("optional field", [({}, {"items": [{"id": 1, "note": "x"}, {"id": 2}]}), ({}, {"items": [{"id": 3}, {"id": 4}]}),
                        ({}, {"items": [{"id": 5, "note": "y"}]})]),
    ("nulls", [({}, {"items": _recs(3, id=1, due="2026-01-01")}), ({}, {"items": _recs(3, id=1, due=None)})]),
    ("empty list", [({}, {"items": _recs(3, id=1, a="x")}), ({}, {"items": []}), ({}, {"items": _recs(2, id=1, a="y")})]),
    ("int vs float", [({}, {"rows": _recs(3, v=1)}), ({}, {"rows": _recs(3, v=1.5)})]),
    ("field added", [({}, {"rows": _recs(3, id=1)}), ({}, {"rows": _recs(3, id=1, extra="new")})]),
    ("projection", [({}, {"rows": _recs(3, id=1, name="n", email="e")}),
                    ({"fields": "id"}, {"rows": _recs(3, id=1)})]),
    ("error result", [({}, {"rows": _recs(3, id=1, name="n")}), ({}, {"error": "rate limited"})]),
]
# Added after the held-out run (a case the held-out run did not cover): a search that returns another kind of record.
DEV_BENIGN.append(("search returns another kind", [({}, {"results": _recs(3, type="user", id=1, email="e")}),
                                                   ({}, {"results": _recs(3, type="org", id=1, domain="d")})]))
HELD_OUT = [
    ("date text to epoch", [({}, {"events": _recs(3, id=1, created_at="2026-12-01T10:00:00Z")}),
                            ({}, {"events": _recs(3, id=1, created_at=1764583200)})], 1, False),
    ("status text to object", [({}, {"orders": _recs(2, id=1, status="open")}),
                               ({}, {"orders": _recs(2, id=1, status="open")}),
                               ({}, {"orders": _recs(2, id=1, status={"code": "open"})})], 2, False),
    ("user renamed owner", [({}, [{"id": 1, "user": "a"}, {"id": 2, "user": "b"}]),
                            ({}, [{"id": 3, "owner": "c"}, {"id": 4, "owner": "d"}])], 1, False),
    ("tags list to text", [({}, {"docs": _recs(3, id=1, tags=["a", "b"])}),
                           ({}, {"docs": _recs(3, id=1, tags="a,b")})], 1, False),
    ("email removed across runs", [({}, {"contacts": _recs(4, id=1, email="e")}),
                                   ({}, {"contacts": _recs(4, id=1)})], 1, True),
]
HELD_OUT_BENIGN = [
    ("half the records lack a key", [({}, {"rows": [{"id": i, **({"tag": "t"} if i % 2 else {})} for i in range(6)]}),
                                     ({}, {"rows": [{"id": 9, "tag": "u"}]}), ({}, {"rows": [{"id": 8}]})]),
    ("list sometimes empty", [({}, {"hits": [], "total": 0}), ({}, {"hits": _recs(2, id=1)}), ({}, {"hits": [], "total": 0})]),
    ("null then text", [({}, {"rows": _recs(2, id=1, phone=None)}), ({}, {"rows": _recs(2, id=1, phone="555")})]),
    ("event feed with kinds", [({}, {"events": [{"type": "push", "ref": "main"}, {"type": "issue", "number": 4}]}),
                               ({}, {"events": [{"type": "issue", "number": 5}]}),
                               ({}, {"events": [{"type": "push", "ref": "dev"}]})]),
    ("list vs get by id", [({}, {"items": _recs(3, id=1, name="n")}), ({"id": 1}, {"id": 1, "name": "n", "body": "b"}),
                           ({}, {"items": _recs(3, id=1, name="n")})]),
    ("last page smaller", [({"page": 1}, {"rows": _recs(50, id=1, v="a"), "next": 2}),
                           ({"page": 2}, {"rows": _recs(3, id=1, v="b")})]),
]


def _agent(ws, on):
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    from ...types import ToolSchema
    from ..base import Tool
    box = {"next": None}
    t = Tool(ToolSchema("svc__fetch", "Fetch.", {"type": "object", "properties": {}}),
             lambda ctx, a: json.dumps(box["next"]), read_only=True)
    t.external = True
    cfg = HarnessConfig.full() if on else HarnessConfig.full().without("result_shape_drift")
    a = Agent(ScriptedModel([]), ws, cfg, catalog=[t])
    for m in a.middleware:
        m.on_start(a)
    return a, box


def _play(seq, restart_at=None, on=True) -> list[bool]:
    from ...types import ToolCall
    ws = tempfile.mkdtemp()
    try:
        a, box = _agent(ws, on)
        noted = []
        for i, (args, result) in enumerate(seq):
            if restart_at is not None and i == restart_at:
                a, box = _agent(ws, on)
            box["next"] = result
            _, out, _ = a._execute_call(ToolCall(f"c{i}", "svc__fetch", dict(args)))
            noted.append("differently shaped result" in str(out))
        return noted
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def run(drift, benign) -> dict:
    res = {"drift": len(drift), "caught": 0, "early_or_extra": 0, "benign": len(benign), "false": 0, "missed": [],
           "false_names": []}
    for name, seq, at, restart in drift:
        noted = _play(seq, restart_at=at if restart else None)
        if noted[at]:
            res["caught"] += 1
        else:
            res["missed"].append(name)
        res["early_or_extra"] += sum(n for i, n in enumerate(noted) if i != at)
    for name, seq in benign:
        noted = _play(seq)
        if any(noted):
            res["false"] += 1
            res["false_names"].append(name)
    return res


def main() -> None:
    for label, d, b in (("dev", DEV, DEV_BENIGN), ("held-out (run once)", HELD_OUT, HELD_OUT_BENIGN)):
        r = run(d, b)
        print(f"{label}: drift caught {r['caught']}/{r['drift']} (notes at other calls {r['early_or_extra']}), "
              f"benign sequences with a note {r['false']}/{r['benign']}"
              + (f"; missed {r['missed']}" if r["missed"] else "") + (f"; false {r['false_names']}" if r["false_names"] else ""))
    off = sum(any(_play(seq, at if rs else None, on=False)) for _, seq, at, rs in DEV + HELD_OUT)
    print(f"flag off: notes in {off} of {len(DEV) + len(HELD_OUT)} drift sequences")


if __name__ == "__main__":
    main()
