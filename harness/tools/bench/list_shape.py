"""Bench for list_shape_repair (tools round 124): list/string shape slips are read as meant or sent back, not
wrapped wrong.

Each case is one parameter schema, the value a model sent and the value it meant. The call goes through the agent
with strict_schema on; the tool records what it received. Outcomes per arm:
  right        the tool got the meant value on the first call
  sent back    the call was refused with a hint (counted as one extra turn; the model is assumed to resend it right)
  silent wrong the tool ran with a value that differs from the meant one, and nobody was told
The held-out set was written before the first run and run once.

    PYTHONPATH=. python3 -m harness.tools.bench.list_shape
"""
from __future__ import annotations

import shutil
import tempfile

S = {"type": "string"}
DEV = [
    ("free tags as one string", {"type": "array", "items": S}, "billing, urgent, vip", ["billing", "urgent", "vip"]),
    ("enum states", {"type": "array", "items": {"type": "string", "enum": ["open", "closed", "pending"]}},
     "open, pending", ["open", "pending"]),
    ("integer ids", {"type": "array", "items": {"type": "integer"}}, "12, 15, 19", [12, 15, 19]),
    ("email format", {"type": "array", "items": {"type": "string", "format": "email"}}, "a@x.com,b@y.org",
     ["a@x.com", "b@y.org"]),
    ("enum item with a comma", {"type": "array", "items": {"type": "string", "enum": ["Smith, John", "Lee, Ann"]}},
     "Smith, John", ["Smith, John"]),
    ("one plain item", {"type": "array", "items": S}, "billing", ["billing"]),
    ("list for comma-separated string", {"type": "string", "description": "Comma-separated email addresses"},
     ["a@x.com", "b@x.com"], "a@x.com,b@x.com"),
    ("list for plain string", {"type": "string", "description": "Search query"}, ["a", "b"], "a b"),
    ("one name containing a comma", {"type": "array", "items": S}, "Smith, John", ["Smith, John"]),
    ("lines as one string", {"type": "array", "items": S}, "step one\nstep two", ["step one", "step two"]),
    ("date format", {"type": "array", "items": {"type": "string", "format": "date"}}, "2026-12-01, 2026-12-08",
     ["2026-12-01", "2026-12-08"]),
    ("list for space-separated string", {"type": "string", "description": "Space-separated list of ports"},
     [80, 443], "80 443"),
]
HELD_OUT = [
    ("pattern channels", {"type": "array", "items": {"type": "string", "pattern": "^#[a-z0-9-]+$"}}, "#eng, #ops",
     ["#eng", "#ops"]),
    ("comma-delimited fields", {"type": "string", "description": "Comma-delimited field names to return"},
     ["id", "name"], "id,name"),
    ("semicolon numbers", {"type": "array", "items": {"type": "number"}}, "1.5; 2; 3.25", [1.5, 2, 3.25]),
    ("free recipients, semicolons", {"type": "array", "items": S}, "Dana; Lee", ["Dana", "Lee"]),
    ("one uuid", {"type": "array", "items": {"type": "string", "format": "uuid"}},
     "3f2a6c1e-8b7d-4e2f-9a1b-2c3d4e5f6a7b", ["3f2a6c1e-8b7d-4e2f-9a1b-2c3d4e5f6a7b"]),
    ("ipv4 list", {"type": "array", "items": {"type": "string", "format": "ipv4"}}, "10.0.0.1, 10.0.0.2",
     ["10.0.0.1", "10.0.0.2"]),
    ("list for 'list of ids' string", {"type": "string", "description": "List of ids"}, ["a", "b"], "a,b"),
    ("address parts", {"type": "string", "description": "Postal address"}, ["1 Main St", "Springfield"],
     "1 Main St, Springfield"),
    ("one integer as string", {"type": "array", "items": {"type": "integer"}}, "42", [42]),
    ("comma tags, array described", {"type": "array", "items": S, "description": "Comma-separated tags"}, "a,b",
     ["a", "b"]),
    ("one enum value", {"type": "array", "items": {"type": "string", "enum": ["low", "high"]}}, "high", ["high"]),
]


def run_case(case, on: bool) -> str:
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    from ...types import ToolCall, ToolSchema
    from ..base import Tool
    _, schema, sent, meant = case
    got = {}

    def fn(ctx, args):
        got["v"] = args.get("x")
        return "ok"
    t = Tool(ToolSchema("svc__do", "Do.", {"type": "object", "properties": {"x": schema}, "required": ["x"]}), fn)
    t.external = True
    cfg = HarnessConfig.full() if on else HarnessConfig.full().without("list_shape_repair")
    ws = tempfile.mkdtemp()
    try:
        a = Agent(ScriptedModel([]), ws, cfg, catalog=[t])
        for m in a.middleware:
            m.on_start(a)
        _, out, err = a._execute_call(ToolCall("c", "svc__do", {"x": sent}))
        if "v" not in got:
            return "sent back"
        return "right" if got["v"] == meant else "silent wrong"
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> None:
    for label, spec in (("dev", DEV), ("held-out (run once)", HELD_OUT)):
        print(f"{label}: {len(spec)} cases")
        for on in (False, True):
            res = [run_case(c, on) for c in spec]
            print(f"  {'on ' if on else 'off'}: right {res.count('right')}, sent back {res.count('sent back')}, "
                  f"silent wrong {res.count('silent wrong')}")
            for c, r in zip(spec, res):
                if r != "right":
                    print(f"      {r}: {c[0]}")


if __name__ == "__main__":
    main()
