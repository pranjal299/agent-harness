"""Bench for long http_get bodies (tools round 51, flag http_focus).

A local API (loopback only) returns a JSON catalog of 300 to 800 records, 40,000 to 110,000 characters. One
record answers the question; where it sits varies by trial. The model asks http_get once, then, if the answer
is not in what it was shown, greps the saved body for the obvious word from the question (only possible when
the body was saved). Six questions, worded the way a person asks, not the way the record is written:

    "how long is the refund window"      record "returns and refunds: refunds within 30 days ..."
    "do you ship to Canada"              record "international shipping: ... Canada and Mexico ..."
    "how long is the warranty"           record "warranty: two year limited warranty ..."
    "is there a bulk discount"           record "volume pricing: orders over 100 units get 12% off"
    "when is support open"               record "customer support: open 9 to 5 Eastern ..."
    "how long do you keep data"          record "privacy: order data is kept for 7 years ..."

Arms (60 trials each, broker.max_chars 6000):
  cut          the old behaviour: the first 6000 characters, the rest is gone
  saved        the body is saved; no focus, so the first part plus a grep of the saved file
  focus        the body is saved and http_get is given the question as `focus`

Measured: answered from the first view, answered at all (after at most one grep), extra calls, tokens shown.

Run: PYTHONPATH=. python3 -m harness.tools.bench.http_focus
"""
from __future__ import annotations

import http.server
import json
import os
import random
import shutil
import tempfile
import threading
from dataclasses import replace
from pathlib import Path
from unittest import mock

from harness import Agent, HarnessConfig, tokens
from harness.models.scripted import ScriptedModel
from harness.types import ToolCall

TOKEN = "bench-token-not-real"
QUESTIONS = [
    ("how long is the refund window", "refund",
     {"name": "returns and refunds", "category": "policy", "notes": "refunds within 30 days with the receipt; "
                                                                    "store credit after that"}),
    ("do you ship to Canada", "Canada",
     {"name": "international shipping", "category": "policy", "notes": "we deliver to Canada and Mexico in 5 to "
                                                                       "9 business days"}),
    ("how long is the warranty", "warranty",
     {"name": "warranty", "category": "policy", "notes": "two year limited warranty on parts and labour"}),
    ("is there a bulk discount", "discount",
     {"name": "volume pricing", "category": "policy", "notes": "orders over 100 units get 12% off the list price"}),
    ("when is support open", "support",
     {"name": "customer support", "category": "contact", "notes": "open 9 to 5 Eastern, Monday to Friday"}),
    ("how long do you keep data", "data",
     {"name": "privacy", "category": "policy", "notes": "order records are kept for 7 years, then deleted"}),
]
ANSWERS = ["30 days", "Canada and Mexico", "two year", "12% off", "9 to 5 Eastern", "7 years"]
NOUNS = ["bracket", "hinge", "valve", "gasket", "sprocket", "bearing", "spring", "clamp", "washer", "rivet"]
ADJ = ["steel", "brass", "nylon", "zinc", "copper", "rubber", "plated", "heavy", "compact", "sealed"]
TRIALS, MAX_CHARS = 60, 6000


def catalog(seed: int) -> dict:
    r = random.Random(f"catalog{seed}")
    n = r.randint(300, 800)
    items = [{"id": i, "name": f"{r.choice(ADJ)} {r.choice(NOUNS)} {r.randint(2, 90)}mm",
              "category": "hardware", "notes": f"{r.choice(ADJ)} finish, ships in {r.randint(1, 5)} days, "
                                               f"pack of {r.choice([1, 5, 10, 25])}"} for i in range(n)]
    q = seed % len(QUESTIONS)
    at = r.randrange(n)
    items[at] = {"id": at, **QUESTIONS[q][2]}
    return {"items": items}


class _Server:
    def __init__(self) -> None:
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seed = int(self.path.split("seed=")[1]) if "seed=" in self.path else 0
                data = json.dumps(catalog(seed)).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()


def arm_cfg(arm: str, port: int):
    base = HarnessConfig.full() if arm != "cut" else HarnessConfig.full().without("http_focus")
    ep = {"base_url": f"http://127.0.0.1:{port}", "secret_env": "BENCH_API_TOKEN"}
    return replace(base, extra={**base.extra, "broker.endpoints": {"shop": ep}, "broker.max_chars": MAX_CHARS})


def trial(arm: str, seed: int, port: int) -> dict:
    q, word, _ = QUESTIONS[seed % len(QUESTIONS)]
    answer = ANSWERS[seed % len(QUESTIONS)]
    ws = Path(tempfile.mkdtemp())
    try:
        a = Agent(ScriptedModel([]), ws, arm_cfg(arm, port))
        args = {"endpoint": "shop", "path": "/catalog", "query": {"seed": seed}}
        if arm == "focus":
            args["focus"] = q
        _, out, _ = a._execute_call(ToolCall("g", "http_get", args))
        shown = tokens.count(out)
        first = answer in out
        found, extra = first, 0
        if not first and "All of it is in " in out:
            rel = out.split("All of it is in ")[1].split(":")[0]
            _, g, _ = a._execute_call(ToolCall("s", "grep", {"pattern": word, "path": rel}))
            extra, shown = 1, shown + tokens.count(g)
            found = answer in g
        return {"first": first, "found": found, "extra": extra, "tokens": shown}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def main() -> None:
    srv = _Server()
    try:
        with mock.patch.dict(os.environ, {"BENCH_API_TOKEN": TOKEN}):
            print("| Arm | Answered from first view | Answered at all | Extra calls | Tokens shown |")
            print("|---|---|---|---|---|")
            for arm in ("cut", "saved", "focus"):
                rs = [trial(arm, s, srv.port) for s in range(TRIALS)]
                n = len(rs)
                print(f"| {arm} | {sum(r['first'] for r in rs)}/{n} | {sum(r['found'] for r in rs)}/{n} | "
                      f"{sum(r['extra'] for r in rs) / n:.2f} | {sum(r['tokens'] for r in rs) / n:.0f} |")
            per_q = {}
            for s in range(TRIALS):
                per_q.setdefault(QUESTIONS[s % len(QUESTIONS)][0], []).append(trial("focus", s, srv.port)["first"])
            print()
            print("focus, first view, by question: " +
                  "; ".join(f"{k}: {sum(v)}/{len(v)}" for k, v in per_q.items()))
    finally:
        srv.close()


if __name__ == "__main__":
    main()
