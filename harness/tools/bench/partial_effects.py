"""Bench for code_partial_effects (tools round 121): a code-mode script that fails partway is not rerun whole.

Simulated services keep records in memory. Each scenario runs a real run_code script (the code-mode subprocess) that
loops over targets and calls a write tool for each, and makes it stop partway in one way: a tool error the script
does not catch (some committed, some not), a timeout or 5xx after the write landed or before it, a bug in the
script's own code after some writes, or errors the script catches before a later one it doesn't. Some scripts also
read between writes; one finishes normally (no note should appear).

Then a simulated agent fixes the script and runs it again with a changed memo argument (so the effect ledger's
exact-repeat check does not apply, as with a recomputed amount or a fixed message). Three agents:

  rerun all       runs the whole script again (what the bare error invites)
  check first     lists the records first where the service has a list tool and skips targets already there; runs
                  everything where it has none
  uses the note   skips targets the note says went through; for those with an unknown outcome, lists first where it
                  can, and otherwise leaves them out and asks (counted as "asked")

Counted: targets written twice (duplicates), targets never written (missed), targets left to ask about, extra read
calls, and the note's accuracy (does its "went through" list equal what the services recorded in the first run,
does it name reads, does a clean script get a note).
The held-out set (other services, error wordings and script shapes) was written before the first run and run once.

    PYTHONPATH=. python3 -m harness.tools.bench.partial_effects
"""
from __future__ import annotations

import json
import re
import shutil
import tempfile

# A scenario: write tools (name, target param, has list tool), the script's loop, and what happens at each call.
# fail: {write index (1-based, across all writes): (message, committed, kind)} where kind is "tool" (ToolError) or
# "raw" (a TimeoutError from the client); catch: write indexes whose error the script catches; bug_after: the script
# raises in its own code right after that many writes.
DEV = [
    {"name": "400 on write 3", "tools": [("billing__send_invoice", "customer", True)], "n": 5,
     "fail": {3: ("HTTP 400: amount must be positive", False, "tool")}},
    {"name": "timeout after commit on write 4", "tools": [("billing__send_invoice", "customer", True)], "n": 5,
     "fail": {4: ("Request timed out after 30s", True, "tool")}},
    {"name": "timeout before commit on write 2", "tools": [("billing__send_invoice", "customer", True)], "n": 5,
     "fail": {2: ("Read timed out", False, "tool")}},
    {"name": "script bug after 3 writes", "tools": [("billing__send_invoice", "customer", True)], "n": 4,
     "bug_after": 3},
    {"name": "caught 400 then 502 after commit", "tools": [("billing__send_invoice", "customer", True)], "n": 6,
     "fail": {2: ("HTTP 400: unknown customer", False, "tool"), 5: ("HTTP 502 Bad Gateway", True, "tool")},
     "catch": [2]},
    {"name": "clean run", "tools": [("billing__send_invoice", "customer", True)], "n": 3},
    {"name": "15 writes then a bug", "tools": [("billing__send_invoice", "customer", True)], "n": 16,
     "bug_after": 15},
    {"name": "reads between writes, 503", "tools": [("billing__send_invoice", "customer", True)], "n": 5,
     "reads": True, "fail": {4: ("HTTP 503 Service Unavailable", False, "tool")}},
    {"name": "two write tools, bug", "tools": [("billing__send_invoice", "customer", True),
                                              ("mail__send_email", "to", False)], "n": 3, "bug_after": 4},
]
HELD_OUT = [
    {"name": "crm 422 on write 2", "tools": [("crm__update_contact", "contact_id", True)], "n": 4,
     "fail": {2: ("422 Unprocessable Entity: phone is not valid", False, "tool")}},
    {"name": "chat post, raw client timeout after commit", "tools": [("slack__post_message", "channel", False)],
     "n": 4, "fail": {3: ("The read operation timed out", True, "raw")}},
    {"name": "tickets, upstream connect error", "tools": [("tickets__create_ticket", "title", True)], "n": 5,
     "fail": {4: ("upstream connect error or disconnect/reset before headers. reset reason: connection termination",
                  True, "tool")}},
    {"name": "ZeroDivisionError after 2 writes", "tools": [("crm__update_contact", "contact_id", True)], "n": 5,
     "bug_after": 2},
    {"name": "two caught refusals then gateway timeout", "tools": [("billing__send_invoice", "customer", True)],
     "n": 6, "fail": {1: ("Connection refused", False, "tool"), 3: ("Connection refused", False, "tool"),
                      6: ("504 Gateway Time-out", False, "tool")}, "catch": [1, 3]},
    {"name": "clean run, two tools with reads", "tools": [("tickets__create_ticket", "title", True),
                                                         ("slack__post_message", "channel", False)], "n": 3,
     "reads": True},
    {"name": "permission denied on write 1", "tools": [("slack__post_message", "channel", False)], "n": 3,
     "fail": {1: ("403 Forbidden: missing scope chat:write", False, "tool")}},
]
# Written after the first held-out run showed the miss (an Envoy reset wording) and before the fix was run; run once.
HELD_OUT_2 = [
    {"name": "500 after commit", "tools": [("orders__create_order", "sku", True)], "n": 4,
     "fail": {3: ("HTTP 500 Internal Server Error", True, "tool")}},
    {"name": "socket closed before commit", "tools": [("orders__create_order", "sku", True)], "n": 4,
     "fail": {2: ("socket closed unexpectedly", False, "tool")}},
    {"name": "429 then uncaught 404", "tools": [("crm__update_contact", "contact_id", True)], "n": 5,
     "fail": {2: ("HTTP 429 Too Many Requests", False, "tool"), 4: ("404 Not Found: no such contact", False, "tool")},
     "catch": [2]},
    {"name": "EOF reading response after commit", "tools": [("mail__send_email", "to", False)], "n": 3,
     "fail": {2: ("Unexpected EOF while reading response body", True, "raw")}},
    {"name": "KeyError after 4 writes, two tools", "tools": [("tickets__create_ticket", "title", True),
                                                           ("slack__post_message", "channel", False)], "n": 3,
     "bug_after": 4},
    {"name": "clean run", "tools": [("crm__update_contact", "contact_id", True)], "n": 2},
]


def _first_run(sc, on: bool):
    """Run the scenario's script once. Returns (records per tool, error text or None, agent, tools)."""
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    from ...types import ToolCall, ToolSchema
    from ..base import Tool, ToolError
    records: dict[str, list[dict]] = {t[0]: [] for t in sc["tools"]}
    count = {"w": 0}
    fail, catch = sc.get("fail", {}), set(sc.get("catch", []))

    def make_write(name, param):
        def fn(ctx, args):
            count["w"] += 1
            i = count["w"]
            if i in fail:
                msg, committed, kind = fail[i]
                if committed:
                    records[name].append(dict(args))
                raise (TimeoutError(msg) if kind == "raw" else ToolError(msg))
            records[name].append(dict(args))
            return "ok"
        return fn

    def make_list(name, param):
        def fn(ctx, args):
            return "\n".join(str(r[param]) for r in records[name]) or "(none)"
        return fn

    catalog = []
    for name, param, has_list in sc["tools"]:
        props = {param: {"type": "string"}, "memo": {"type": "string"}}
        w = Tool(ToolSchema(name, "Write.", {"type": "object", "properties": props, "required": [param]}),
                 make_write(name, param))
        w.external = True
        catalog.append(w)
        if has_list:
            ns = name.split("__")[0]
            r = Tool(ToolSchema(f"{ns}__list_{name.split('__')[1]}", "List.", {"type": "object", "properties": {}}),
                     make_list(name, param), read_only=True)
            r.external = True
            catalog.append(r)
    cfg = HarnessConfig.full() if on else HarnessConfig.full().without("code_partial_effects")
    ws = tempfile.mkdtemp()
    a = Agent(ScriptedModel([]), ws, cfg, catalog=catalog)
    for m in a.middleware:
        m.on_start(a)
    code = _script(sc, catch)
    _, out, err = a._execute_call(ToolCall("s1", "run_code", {"code": code}))
    return records, (str(out) if err else None), a, ws


def _script(sc, catch) -> str:
    """The script: for each target, call each write tool in turn. Writes are counted across tools."""
    lines = ["w = 0", f"for i in range({sc['n']}):"]
    for name, param, has_list in sc["tools"]:
        call = f"tools.{name}(**{{{param!r}: 't' + str(i), 'memo': 'v1'}})"
        lines += ["    w += 1"]
        if catch:
            lines += [f"    if w in {sorted(catch)!r}:", "        try:", f"            {call}",
                      "        except Exception as e:", "            print('skipped', w, e)", "    else:",
                      f"        {call}"]
        else:
            lines += [f"    {call}"]
        if sc.get("bug_after"):
            bug = "1 / 0" if "ZeroDivision" in sc["name"] else "{}['missing']"
            lines += [f"    if w == {sc['bug_after']}:", f"        {bug}"]
        if sc.get("reads") and has_list:
            ns = name.split("__")[0]
            lines += [f"    tools.{ns}__list_{name.split('__')[1]}()"]
    lines += ["print('done', w)"]
    return "\n".join(lines)


_ENTRY = re.compile(r"(\w+__\w+)\((\{[^()]*?\})\)")


def _parse(note: str) -> tuple[set, set, bool]:
    done, unknown, gap = set(), set(), False
    if "[harness]" not in note:
        return done, unknown, gap
    body = note[note.index("[harness]"):]
    head, _, tail = body.partition("Outcome unknown")
    for part, into in ((head, done), (tail, unknown)):
        for name, js in _ENTRY.findall(part):
            try:
                args = json.loads(js)
            except ValueError:
                continue
            target = next(v for k, v in args.items() if k != "memo")
            into.add((name, target))
    gap = "more in between" in head
    return done, unknown, gap


def run(spec, on: bool, agent: str) -> dict:
    res = {"n": 0, "dup": 0, "missed": 0, "asked": 0, "reads": 0, "list_exact": 0, "with_effects": 0,
           "false_notes": 0, "reads_named": 0}
    for sc in spec:
        records, err, a, ws = _first_run(sc, on)
        try:
            res["n"] += 1
            landed = {(name, r[param]) for name, param, _ in sc["tools"] for r in records[name]}
            if err is None:
                continue
            done, unknown, gap = _parse(err)
            want = [(name, param, has_list, f"t{i}") for i in range(sc["n"]) for name, param, has_list in sc["tools"]]
            if gap:  # writes are in loop order; the note names the first and last, so everything between went too
                order = [(w[0], w[3]) for w in want]
                last = max(order.index(x) for x in done)
                done = done | set(order[:last + 1])
            if landed or done or unknown:
                res["with_effects"] += 1
                committed_unknown = {(n, f"t{(i - 1) // len(sc['tools'])}") for i, (m, c, k) in sc.get("fail", {}).items()
                                     for n in [sc["tools"][(i - 1) % len(sc["tools"])][0]] if c}
                res["list_exact"] += (done | (unknown & committed_unknown)) == landed and not (done & unknown)
            res["reads_named"] += "__list_" in err.split("[harness]")[-1] if "[harness]" in err else 0
            # Second run: every (tool, target) pair the task needs.
            seen_lists: dict[str, set] = {}
            for name, param, has_list, target in want:
                key = (name, target)
                if agent == "rerun all":
                    send = True
                elif agent == "check first":
                    if has_list:
                        if name not in seen_lists:
                            res["reads"] += 1
                            seen_lists[name] = {r[param] for r in records[name]}
                        send = target not in seen_lists[name]
                    else:
                        send = True
                else:  # uses the note
                    if key in done:
                        send = False
                    elif key in unknown:
                        if has_list:
                            if name not in seen_lists:
                                res["reads"] += 1
                                seen_lists[name] = {r[param] for r in records[name]}
                            send = target not in seen_lists[name]
                        else:
                            res["asked"] += 1
                            continue
                    else:
                        send = True
                if send:
                    records[name].append({param: target, "memo": "v2"})
            for name, param, _ in sc["tools"]:
                for i in range(sc["n"]):
                    c = sum(1 for r in records[name] if r[param] == f"t{i}")
                    res["dup"] += c > 1
                    res["missed"] += c == 0 and (name, f"t{i}") not in _asked(sc, unknown, agent)
        finally:
            shutil.rmtree(ws, ignore_errors=True)
    return res


def _asked(sc, unknown, agent):
    if agent != "uses the note":
        return set()
    lists = {n for n, _, has in sc["tools"] if has}
    return {k for k in unknown if k[0] not in lists}


def clean_notes(spec) -> int:
    n = 0
    for sc in spec:
        if sc.get("fail") or sc.get("bug_after"):
            continue
        _, err, _, ws = _first_run(sc, True)
        shutil.rmtree(ws, ignore_errors=True)
        n += err is not None
    return n


def main() -> None:
    for label, spec in (("dev", DEV), ("held-out 1", HELD_OUT), ("held-out 2 (run once)", HELD_OUT_2)):
        print(f"{label}, {len(spec)} scripts:")
        for on, agent in ((False, "rerun all"), (False, "check first"), (True, "uses the note")):
            r = run(spec, on, agent)
            extra = (f", note exact on {r['list_exact']}/{r['with_effects']} failed scripts with effects, reads named "
                     f"{r['reads_named']}, notes on clean scripts {clean_notes(spec)}") if on else ""
            print(f"  {agent:14s} ({'on' if on else 'off'}): duplicates {r['dup']}, missed {r['missed']}, asked "
                  f"{r['asked']}, extra reads {r['reads']}{extra}")


if __name__ == "__main__":
    main()
