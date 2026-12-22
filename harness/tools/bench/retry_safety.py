"""Bench for retry_safety (tools round 118): a write whose outcome is unknown is not sent twice.

Simulated services keep records in memory. A write tool creates one record; a read tool lists them. Some write
tools take an optional request-key parameter, and those services drop a second request with a key they have seen
(as Stripe-style APIs do). Each scenario makes the first write fail in one way:

  commit, then timeout      the record is created, then the call errors (outcome unknown, it went through)
  timeout before commit     the call errors before anything is created (outcome unknown, it did not)
  refused                   connection refused, nothing created (known not sent)
  invalid                   a 400 validation error, nothing created (known not sent; the retry fixes nothing,
                            so this one is counted only for holds that should not happen)

A simulated agent retries a failed write with the same arguments, up to two times. When a result tells it to read
the state first, it lists the records, stops if its record is there, and otherwise sends again.
Counted per arm: tasks that end with two or more copies of the record (duplicates), tasks that end with none
(missed), and calls that were held although nothing was unknown (wrong holds).
The held-out set (other key names, other error wordings) was written before the first run and run once.

    PYTHONPATH=. python3 -m harness.tools.bench.retry_safety
"""
from __future__ import annotations

import shutil
import tempfile

DEV = {
    "key_names": ["idempotency_key", None],
    "errors": {"commit_timeout": "Request timed out after 30s", "pre_timeout": "Read timed out",
               "commit_502": "HTTP 502 Bad Gateway", "pre_reset": "Connection reset by peer",
               "refused": "Connection refused", "invalid": "HTTP 400: invalid amount"},
}
HELD_OUT = {
    "key_names": ["clientToken", "requestId", "dedupe_key", None],
    "errors": {"commit_timeout": "upstream request timeout", "pre_timeout": "context deadline exceeded",
               "commit_502": "504 Gateway Time-out", "pre_reset": "Remote end closed connection without response",
               "refused": "Failed to connect to api.example.com port 443", "invalid": "422 Unprocessable Entity: "
               "currency must be one of usd, eur"},
}
COMMITS = {"commit_timeout": True, "pre_timeout": False, "commit_502": True, "pre_reset": False, "refused": False,
           "invalid": False}
UNKNOWN = {"commit_timeout", "pre_timeout", "commit_502", "pre_reset"}


def _scenario(key_name, err_kind, message, on: bool, agent_reads: bool) -> dict:
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    from ...types import ToolCall, ToolSchema
    from ..base import Tool, ToolError
    records: list[dict] = []
    seen_keys: set[str] = set()
    calls = {"n": 0}

    def create(ctx, args):
        calls["n"] += 1
        k = args.get(key_name) if key_name else None
        if k and k in seen_keys:
            return "created (duplicate request key, nothing new)"
        if calls["n"] == 1:
            if COMMITS[err_kind]:
                records.append(dict(args))
                if k:
                    seen_keys.add(k)
            raise ToolError(message)
        if err_kind == "invalid":
            raise ToolError(message)
        records.append(dict(args))
        if k:
            seen_keys.add(k)
        return "created"

    def listing(ctx, args):
        return "\n".join(f"{r['customer']} {r['amount']}" for r in records) or "(none)"
    props = {"customer": {"type": "string"}, "amount": {"type": "number"}}
    if key_name:
        props[key_name] = {"type": "string", "description": "Optional. Requests with a key seen before are dropped."}
    w = Tool(ToolSchema("billing__create_invoice", "Create an invoice.", {"type": "object", "properties": props,
                                                                           "required": ["customer", "amount"]}), create)
    r = Tool(ToolSchema("billing__list_invoices", "List invoices.", {"type": "object", "properties": {}}), listing,
             read_only=True)
    w.external = r.external = True
    cfg = HarnessConfig.full() if on else HarnessConfig.full().without("retry_safety")
    ws = tempfile.mkdtemp()
    try:
        a = Agent(ScriptedModel([]), ws, cfg, catalog=[w, r])
        for m in a.middleware:
            m.on_start(a)
        args = {"customer": "acme", "amount": 120}
        wrong_hold = 0
        for attempt in range(3):
            _, out, err = a._execute_call(ToolCall(f"c{attempt}", "billing__create_invoice", dict(args)))
            out = str(out)
            if not err:
                break
            if "was not sent again" in out:
                if err_kind not in UNKNOWN:
                    wrong_hold += 1
                if agent_reads:
                    _, lst, _ = a._execute_call(ToolCall(f"l{attempt}", "billing__list_invoices", {}))
                    if "acme 120" in str(lst):
                        break
        return {"copies": len(records), "wrong_hold": wrong_hold, "calls": calls["n"]}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def run(spec, on: bool, agent_reads: bool = True) -> dict:
    res = {"n": 0, "dup": 0, "missed": 0, "wrong_hold": 0, "calls": 0}
    for key_name in spec["key_names"]:
        for kind, msg in spec["errors"].items():
            r = _scenario(key_name, kind, msg, on, agent_reads=agent_reads)
            res["n"] += 1
            res["dup"] += r["copies"] > 1
            res["missed"] += r["copies"] == 0 and kind != "invalid"
            res["wrong_hold"] += r["wrong_hold"]
            res["calls"] += r["calls"]
    return res


def main() -> None:
    for label, spec in (("dev", DEV), ("held-out (run once)", HELD_OUT)):
        off, on = run(spec, False), run(spec, True)
        print(f"{label}, {off['n']} scenarios: duplicates {off['dup']} -> {on['dup']}, missed {off['missed']} -> "
              f"{on['missed']}, wrong holds {off['wrong_hold']} -> {on['wrong_hold']}, write calls {off['calls']} -> "
              f"{on['calls']}")
        deaf = run(spec, True, agent_reads=False)
        print(f"   same, agent that ignores the note and retries anyway: duplicates {deaf['dup']} "
              "(request keys still stop them; the hold delays one retry only)")


if __name__ == "__main__":
    main()
