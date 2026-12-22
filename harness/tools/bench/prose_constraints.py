"""Bench for schema_from_prose (tools round 114).

Part 1, extraction: parameter descriptions written the way MCP servers write them, each labeled with the closed
list or range it states (or none). Counted: exact derivations, wrong derivations (an enum or bound that is not
stated, the costly error since it refuses valid values), misses.
Part 2, silent failures (SilentProbe, arXiv 2609.00035): a ticket tool whose server answers an unknown status
with an empty list and no error, as many APIs do. The model passes near-miss values. Counted per arm: wrong
values that reach the server and come back as a silent empty result, versus an honest error before the call.

    PYTHONPATH=. python3 -m harness.tools.bench.prose_constraints
"""
from __future__ import annotations

import json
import shutil
import tempfile

S, N = "string", "integer"
# (type, description, expected): expected is a list (enum), a dict (bounds) or None
CORPUS = [
    (S, "Ticket status. One of: open, closed, pending.", ["open", "closed", "pending"]),
    (S, "Sort order, must be one of 'asc' or 'desc'.", ["asc", "desc"]),
    (S, "Allowed values: draft|published|archived", ["draft", "published", "archived"]),
    (S, "Output format. Either `json` or `csv`.", ["json", "csv"]),
    (S, "Valid values are us-east-1, eu-west-1, ap-south-1.", ["us-east-1", "eu-west-1", "ap-south-1"]),
    (S, "Granularity of the series; possible values: hour, day, week, month.", ["hour", "day", "week", "month"]),
    (S, "Visibility. Accepted values are public and private.", ["public", "private"]),
    (S, "Sort field, e.g. name, created_at.", None),
    (S, "The label to filter by, such as bug or feature.", None),
    (S, "One of the most common fields is name.", None),
    (S, "Either a user id or an email address.", None),
    (S, "Search query in Lucene syntax.", None),
    (S, "Repository in owner/name form.", None),
    (S, "Priority (low, medium, high).", None),
    (S, "Status to set, for example done, todo, and so on.", None),
    (S, "Must be one of the IDs returned by list_projects.", None),
    (N, "Page size, between 1 and 100.", {"minimum": 1, "maximum": 100}),
    (N, "Maximum number of results, at most 50.", {"maximum": 50}),
    (N, "Number of days to look back.", None),
    (N, "Offset, at least 0.", {"minimum": 0}),
    (N, "Timeout in seconds (the server uses 30 by default).", None),
]
HELD = [  # written after the extractor, run once
    (S, "Must be either \"read\" or \"write\".", ["read", "write"]),
    (S, "Supported values are: png, jpeg, webp.", ["png", "jpeg", "webp"]),
    (S, "Environment name, like staging or prod.", None),
    (S, "Choose the language of the reply (en, de, fr...).", None),
    (N, "Limit, up to 200 rows.", {"maximum": 200}),
    (N, "Retries between attempts and failures.", None),
]


def score(corpus) -> dict:
    from ..prose import derive
    r = {"cases": len(corpus), "exact": 0, "wrong": [], "missed": []}
    for typ, desc, want in corpus:
        new, _ = derive({"type": "object", "properties": {"p": {"type": typ, "description": desc}}})
        p = new["properties"]["p"]
        got = p.get("enum") if typ == S else ({k: p[k] for k in ("minimum", "maximum") if k in p} or None)
        if got == want:
            r["exact"] += 1
        elif got is not None:
            r["wrong"].append(desc)
        else:
            r["missed"].append(desc)
    return r


WRONG = ["Closed", "in-progress", "resolved", "OPEN", "pendng"]
RIGHT = ["open", "closed", "pending"]


def run_silent() -> dict:
    from ... import Agent, HarnessConfig
    from ...models.scripted import ScriptedModel
    from ...types import ToolCall, ToolSchema
    from ..base import Tool
    data = [{"id": i, "status": s} for i, s in enumerate(["open", "closed", "pending", "open"])]
    res = {}
    for on in (False, True):
        cfg = HarnessConfig.full() if on else HarnessConfig.full().without("schema_from_prose")
        r = {"wrong_values": len(WRONG), "silent_empty": 0, "honest_error": 0, "did_you_mean": 0,
             "right_values": len(RIGHT), "right_refused": 0}
        ws = tempfile.mkdtemp()
        try:
            t = Tool(ToolSchema("tickets__list", "List tickets by status.", {"type": "object", "properties": {
                "status": {"type": "string", "description": "Ticket status. One of: open, closed, pending."}},
                "required": ["status"]}),
                lambda ctx, a: json.dumps({"tickets": [d for d in data if d["status"] == a["status"]]}), read_only=True)
            t.external = True
            a = Agent(ScriptedModel([]), ws, cfg, catalog=[t])
            for m in a.middleware:
                m.on_start(a)
            for v in WRONG + RIGHT:
                _, out, err = a._execute_call(ToolCall("c", "tickets__list", {"status": v}))
                out = str(out)
                if v in RIGHT:
                    r["right_refused"] += bool(err)
                elif err:
                    r["honest_error"] += 1
                    r["did_you_mean"] += "did you mean" in out
                elif '"tickets": []' in out or "tickets[0]" in out or "{}" in out or '"tickets"' not in out:
                    r["silent_empty"] += 1
        finally:
            shutil.rmtree(ws, ignore_errors=True)
        res["on" if on else "off"] = r
    return res


if __name__ == "__main__":
    print(json.dumps({"extraction": score(CORPUS), "held": score(HELD), "silent": run_silent()}, indent=1))
