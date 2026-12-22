"""Bench for result_consistency_check (tools round 97).

A fixture MCP server (tests/fixtures/fake_mcp_faults.py) answers each call with a scripted text, served as a
successful result. Faults (from the tool-response interruption study in the ideas log): truncated JSON,
malformed JSON, a different record id, a different page, a filter none of the records match, a count that
does not match its list, a field missing after earlier results had it, a renamed field, a field whose type
changed. Benign: normal results with case, type, date-prefix and alias differences, paging totals, plain
text, projections. Counted: results the model sees with a harness note, flag off and on.

Run: PYTHONPATH=. python3 -m harness.tools.bench.result_consistency
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

SERVER = str(Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fake_mcp_faults.py")
REC = {"id": 5, "name": "Widget", "price": 12.5, "stock": 3}


def _orders(status, n, page=None, **extra):
    d = {"orders": [{"id": i, "status": status} for i in range(n)], **extra}
    if page is not None:
        d["page"] = page
    return d


J = json.dumps
# (label, warm-up calls [(tool, args, reply)], (tool, args, reply)) for the scored call
FAULTS = [
    ("truncated JSON", [], ("get_record", {"id": 5}, J({**REC, "notes": "x" * 80})[:60])),
    ("malformed JSON", [], ("get_record", {"id": 5}, '{"id": 5, "name": "Widget",, "price": 12.5}')),
    ("different record id", [], ("get_record", {"id": 5}, J({**REC, "id": 7}))),
    ("different page", [], ("list_orders", {"status": "open", "page": 2}, J(_orders("open", 3, page=1)))),
    ("filter not applied", [], ("list_orders", {"status": "open"}, J(_orders("closed", 4)))),
    ("count does not match list", [], ("list_orders", {}, J({"count": 3, "orders": [{"id": 1}, {"id": 2}]}))),
    ("field missing", [("get_record", {"id": 1}, J({**REC, "id": 1})), ("get_record", {"id": 2}, J({**REC, "id": 2}))],
     ("get_record", {"id": 3}, J({"id": 3, "name": "Gear", "stock": 1}))),
    ("field renamed", [("get_record", {"id": 1}, J({**REC, "id": 1})), ("get_record", {"id": 2}, J({**REC, "id": 2}))],
     ("get_record", {"id": 3}, J({"id": 3, "name": "Gear", "cost": 4.0, "stock": 1}))),
    ("field type changed", [("get_record", {"id": 1}, J({**REC, "id": 1})), ("get_record", {"id": 2}, J({**REC, "id": 2}))],
     ("get_record", {"id": 3}, J({**REC, "id": 3, "price": "4.00 USD"}))),
]
BENIGN = [
    ("case differs", [], ("get_record", {"id": "abc-12"}, J({**REC, "id": "ABC-12"}))),
    ("number vs string id", [], ("get_record", {"id": 5}, J({**REC, "id": "5"}))),
    ("search query normalized", [], ("search", {"query": "paris hotels"}, J({"query": "Paris Hotels", "results": [1]}))),
    ("single word query echoed with more", [], ("search", {"query": "bob"}, J({"query": "bob smith", "results": []}))),
    ("date prefix", [], ("list_orders", {"since": "2026-12-01"}, J({"since": "2026-12-01T00:00:00Z", "orders": []}))),
    ("alias me", [], ("list_orders", {"user": "me"}, J({"user": "alice", "orders": []}))),
    ("page matches", [], ("list_orders", {"status": "open", "page": 2},
                          J(_orders("open", 2, page=2, count=2, total=40, has_more=True)))),
    ("count is a total with paging", [], ("list_orders", {}, J({"count": 50, "orders": [{"id": 1}] * 10,
                                                                 "next_cursor": "c2"}))),
    ("filter mixed results", [], ("list_orders", {"status": "open"},
                                   J({"orders": [{"status": "open"}, {"status": "closed"}]}))),
    ("plain text", [], ("search", {"query": "x"}, "Found 3 results: widget, gear, bolt.")),
    ("text with braces later", [], ("search", {"query": "x"}, "Result {not json} here")),
    ("projection asked", [("get_record", {"id": 1}, J({**REC, "id": 1})), ("get_record", {"id": 2}, J({**REC, "id": 2}))],
     ("get_record", {"id": 3, "fields": "name"}, J({"id": 3, "name": "Gear"}))),
    ("nullable field", [("get_record", {"id": 1}, J({**REC, "id": 1})), ("get_record", {"id": 2}, J({**REC, "id": 2}))],
     ("get_record", {"id": 3}, J({**REC, "id": 3, "price": None}))),
    ("limit echoed", [], ("search", {"query": "x", "limit": 10}, J({"limit": 10, "results": [1, 2]}))),
    ("count matches", [], ("list_orders", {}, J({"count": 2, "orders": [{"id": 1}, {"id": 2}]}))),
]


def run() -> dict:
    from harness import Agent, HarnessConfig
    from harness.models.scripted import ScriptedModel
    from harness.tools.mcp import MCPClient
    from harness.types import ToolCall
    res = {}
    for on in (False, True):
        cfg = HarnessConfig.full() if on else HarnessConfig.full().without("result_consistency_check")
        r = {"faults_noted": [], "faults": len(FAULTS), "benign_noted": [], "benign": len(BENIGN), "errors": 0}
        for group, cases in (("faults_noted", FAULTS), ("benign_noted", BENIGN)):
            for label, warm, scored in cases:
                ws = Path(tempfile.mkdtemp())
                reply = ws / "reply.txt"
                c = MCPClient([sys.executable, SERVER], name="shop",
                              env={**os.environ, "FAKE_REPLY_FILE": str(reply)}).start()
                try:
                    a = Agent(ScriptedModel([]), ws, cfg, catalog=c.as_tools())
                    for tool, args, text in warm + [scored]:
                        reply.write_text(text)
                        _, out, err = a._execute_call(ToolCall("c", f"shop__{tool}", args))
                    r["errors"] += bool(err)
                    if "[harness] This result" in str(out) or "[harness] In this result" in str(out):
                        r[group].append(label)
                finally:
                    c.close()
                    shutil.rmtree(ws, ignore_errors=True)
        res["on" if on else "off"] = r
    return res


if __name__ == "__main__":
    for k, v in run().items():
        print(f"flag {k}: faults noted {len(v['faults_noted'])}/{v['faults']}; benign noted "
              f"{len(v['benign_noted'])}/{v['benign']} {v['benign_noted']}; missed "
              f"{[f[0] for f in FAULTS if f[0] not in v['faults_noted']]}; errors {v['errors']}")


# Held out: written after the checks were built and run once, not used to tune them.
HELD_FAULTS = [
    ("truncated list", [], ("list_orders", {}, '[{"id": 1, "status": "open"}, {"id": 2, "sta')),
    ("string id off by one", [], ("get_record", {"id": "ord-77"}, J({**REC, "id": "ord-78"}))),
    ("page inside a meta object", [], ("list_orders", {"page": 3}, J({"meta": {"page": 2}, "orders": [{"id": 1}]}))),
    ("num_results mismatch", [], ("search", {"query": "x"}, J({"num_results": 5, "results": ["a", "b"]}))),
    ("field missing after three", [("get_record", {"id": i}, J({**REC, "id": i})) for i in (1, 2, 3)],
     ("get_record", {"id": 4}, J({"id": 4, "name": "Bolt", "price": 1.0}))),
]
HELD_BENIGN = [
    ("id only inside a wrapper", [], ("get_record", {"id": 5}, J({"data": {**REC, "id": 9}}))),
    ("trailing whitespace", [], ("get_record", {"id": 5}, J(REC) + "\n\n")),
    ("upper-case filter", [], ("list_orders", {"status": "OPEN"}, J(_orders("open", 2)))),
    ("some records lack the key", [], ("list_orders", {"status": "open"},
                                        J({"orders": [{"id": 1}, {"id": 2, "status": "open"}]}))),
    ("month prefix", [], ("list_orders", {"since": "2026-12"}, J({"since": "2026-12-01", "orders": []}))),
    ("no page field", [], ("list_orders", {"page": 1}, J(_orders("open", 2)))),
    ("array of strings", [], ("search", {"query": "x"}, J(["a", "b", "c"]))),
    ("null echo", [], ("search", {"query": "x"}, J({"query": None, "results": []}))),
    ("5 vs 5.0", [], ("get_record", {"id": 5}, J({**REC, "id": 5.0}))),
    ("bool as string", [], ("search", {"query": "x", "limit": 3}, J({"limit": "3", "results": []}))),
]


def run_held() -> dict:
    global FAULTS, BENIGN
    saved = FAULTS, BENIGN
    FAULTS, BENIGN = HELD_FAULTS, HELD_BENIGN
    try:
        return run()
    finally:
        FAULTS, BENIGN = saved


# Held out for round 104 (fields echoed inside meta/pagination/query objects): written after the change, run once.
HELD3_FAULTS = [
    ("pagination echo shows another page", [], ("list_orders", {"page": 4},
                                                J({"pagination": {"page": 1}, "orders": [{"id": 1}]}))),
    ("query echo shows the default filter", [], ("list_orders", {"status": "closed"},
                                                  J({"query": {"status": "open"}, "orders": [{"id": 1}]}))),
    ("meta count does not match", [], ("list_orders", {}, J({"meta": {"count": 10}, "orders": [{"id": 1}] * 3}))),
    ("request echo has another id", [], ("get_record", {"id": "u-71"}, J({"request": {"id": "u-17"}, "name": "x"}))),
]
HELD3_BENIGN = [
    ("meta page matches", [], ("list_orders", {"page": 2}, J({"meta": {"page": 2, "total": 90}, "orders": []}))),
    ("meta count with a cursor", [], ("list_orders", {}, J({"meta": {"count": 3, "next_cursor": "x"},
                                                             "orders": [{"id": 1}]}))),
    ("count is a total with a next link", [], ("list_orders", {}, J({"meta": {"count": 50},
                                                                      "links": {"next": "/orders?page=2"},
                                                                      "orders": [{"id": 1}] * 10}))),
    ("query echo differs only in case", [], ("search", {"query": "paris"}, J({"params": {"query": "Paris"},
                                                                               "results": []}))),
    ("params echo with a time added", [], ("list_orders", {"since": "2026-12-01"},
                                            J({"params": {"since": "2026-12-01T00:00:00Z"}, "orders": []}))),
    ("alias in meta", [], ("list_orders", {"user": "me"}, J({"meta": {"user": "alice"}, "orders": []}))),
]


def run_held3() -> dict:
    global FAULTS, BENIGN
    saved = FAULTS, BENIGN
    FAULTS, BENIGN = HELD3_FAULTS, HELD3_BENIGN
    try:
        return run()
    finally:
        FAULTS, BENIGN = saved


# Round 106: withhold mode. Each broken answer comes either once (a passing fault: the second call is fine) or
# twice (a lasting fault). Counted per mode: broken content shown to the model as data (with or without a note),
# good content recovered, calls withheld as errors, and extra calls made. Benign results must pass unchanged
# with no extra call, and a tool that is not read-only must never be called twice.
def _good(tool, args):
    """A correct answer to this call: what a passing fault would have returned the second time."""
    if tool == "get_record":
        return J({**REC, "id": args.get("id", 5)})
    if tool == "list_orders":
        return J(_orders(args.get("status", "open"), 3, page=args.get("page")))
    return J({"results": [1, 2]})
SEP = "\n<<<NEXT>>>\n"


def run_withhold() -> dict:
    from harness import Agent, HarnessConfig
    from harness.models.scripted import ScriptedModel
    from harness.tools.mcp import MCPClient
    from harness.types import ToolCall
    from dataclasses import replace
    res = {}
    for mode in ("note", "withhold"):
        base = HarnessConfig.full()
        cfg = replace(base, extra={**base.extra, "result_consistency_check.mode": mode})
        r = {"passing": len(FAULTS), "lasting": len(FAULTS), "broken_shown": 0, "recovered": 0, "withheld": 0,
             "extra_calls": 0, "benign_changed": [], "benign_extra_calls": 0, "write_tool_calls_twice": 0}
        for kind in ("passing", "lasting", "benign", "write"):
            cases = BENIGN if kind == "benign" else FAULTS
            for label, warm, (tool, args, text) in cases:
                ws = Path(tempfile.mkdtemp())
                reply = ws / "reply.txt"
                c = MCPClient([sys.executable, SERVER], name="shop",
                              env={**os.environ, "FAKE_REPLY_FILE": str(reply)}).start()
                try:
                    tools = c.as_tools()
                    if kind == "write":
                        for t in tools:
                            t.read_only = False
                    a = Agent(ScriptedModel([]), ws, cfg, catalog=tools)
                    for wt, wa, wtext in warm:
                        reply.write_text(wtext)
                        a._execute_call(ToolCall("w", f"shop__{wt}", wa))
                    before = a.stats.get("mcp_calls", None)
                    good = _good(tool, args)
                    second = good if kind == "passing" else text
                    reply.write_text(text + SEP + second + SEP + "SHOULD-NOT-BE-READ")
                    _, out, err = a._execute_call(ToolCall("c", f"shop__{tool}", args))
                    out = str(out)
                    extra = a.stats.get("consistency_retries", 0)
                    if kind == "benign":
                        r["benign_extra_calls"] += extra
                        if err or "[harness]" in out.replace("[harness] Scope:", ""):  # scope lines (round 123) are not this check's
                            r["benign_changed"].append(label)
                        continue
                    if kind == "write":
                        r["write_tool_calls_twice"] += extra
                        continue
                    r["extra_calls"] += extra
                    if err:
                        r["withheld"] += 1
                    elif "first answer to this call was broken" in out:
                        r["recovered"] += 1
                    else:
                        r["broken_shown"] += 1
                finally:
                    c.close()
                    shutil.rmtree(ws, ignore_errors=True)
        res[mode] = r
    return res


def run_withhold_held() -> dict:
    """Withhold mode on the held-out sets (rounds 97 and 104), not used to build it."""
    global FAULTS, BENIGN
    saved = FAULTS, BENIGN
    FAULTS, BENIGN = HELD_FAULTS + HELD3_FAULTS, HELD_BENIGN + HELD3_BENIGN
    try:
        return run_withhold()
    finally:
        FAULTS, BENIGN = saved
