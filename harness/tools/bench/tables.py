"""Bench for result_tables: tokens saved on API-shaped JSON results, and proof that nothing is lost.

Payloads follow the shapes public APIs return (field names as in their docs, values generated): GitHub issues
(user object, label list, body text), Stripe-style charges (nested billing object), Jira search results
(deeply nested fields), Slack history, calendar events, file listings, log search hits, product search,
a sparse list whose records share few keys, and a short two-item list. Each is cut to 25 items first, as
result_shaping does.

For each shape: tokens as JSON the way shaping writes it today (json.dumps with spaces), as minified JSON
(what removing spaces alone would buy), and as the table; with two counters, the harness's chars/4 and a
punctuation-aware proxy (each word and each symbol one token), closer to how BPE tokenizers split JSON.
"lossless" checks that untabulate(table) == the original value.

Usage: python -m harness.tools.bench.tables [--seed 0] [--rows 25]
"""
from __future__ import annotations

import argparse
import json
import random
import re

from harness import tokens
from harness.tools.shaping import shape
from harness.tools.tables import is_table_text, tabulate, untabulate

WORDS = ("fix crash when config missing parser handles unicode slow startup on large repos add retry to client "
         "docs typo in readme flaky test timeout memory leak in watcher support python 3.13 refactor loader "
         "improve error message for bad token update dependency pin").split()


def _text(r: random.Random, lo: int, hi: int) -> str:
    return " ".join(r.choice(WORDS) for _ in range(r.randint(lo, hi)))


def _ts(r: random.Random) -> str:
    return f"2026-{r.randint(1, 12):02d}-{r.randint(1, 28):02d}T{r.randint(0, 23):02d}:{r.randint(0, 59):02d}:00Z"


def github_issues(r):
    return [{"id": 2000000000 + r.randint(0, 99999999), "number": 1000 + i, "title": _text(r, 3, 9).capitalize(),
             "state": r.choice(["open", "closed"]), "user": {"login": r.choice(["octo", "dev-a", "mx2", "lin"]),
                                                             "id": r.randint(1000, 99999)},
             "labels": [{"name": n, "color": r.choice(["d73a4a", "a2eeef", "7057ff"])}
                        for n in r.sample(["bug", "docs", "perf", "good first issue"], r.randint(0, 2))],
             "comments": r.randint(0, 40), "created_at": _ts(r), "updated_at": _ts(r),
             "html_url": f"https://github.com/acme/widget/issues/{1000 + i}", "body": _text(r, 10, 40)}
            for i in range(40)]


def charges(r):
    return {"object": "list", "has_more": True, "url": "/v1/charges",
            "data": [{"id": f"ch_{r.getrandbits(48):012x}", "object": "charge", "amount": r.randint(500, 90000),
                      "currency": "usd", "status": r.choice(["succeeded", "failed", "pending"]), "paid": True,
                      "refunded": r.random() < 0.1, "created": 1765000000 + r.randint(0, 9999999),
                      "billing_details": {"name": r.choice(["Ana Ruiz", "Bo Chen", "Kim Lee"]),
                                          "email": f"user{r.randint(1, 999)}@example.com"},
                      "description": r.choice([None, "Subscription renewal", "One-time setup"])}
                     for _ in range(30)]}


def jira(r):
    return {"startAt": 0, "maxResults": 25, "total": 214,
            "issues": [{"id": str(10000 + i), "key": f"OPS-{300 + i}",
                        "fields": {"summary": _text(r, 4, 10), "status": {"name": r.choice(["To Do", "In Progress", "Done"])},
                                   "assignee": {"displayName": r.choice(["Sam Park", "Ari Gold"])},
                                   "priority": {"name": r.choice(["High", "Medium", "Low"])},
                                   "updated": _ts(r)}} for i in range(25)]}


def slack(r):
    return {"ok": True, "has_more": False,
            "messages": [{"type": "message", "user": f"U0{r.randint(10000, 99999)}", "text": _text(r, 4, 25),
                          "ts": f"{1765000000 + i * 37}.{r.randint(100000, 999999)}",
                          **({"thread_ts": f"{1765000000}.000100", "reply_count": r.randint(1, 9)} if r.random() < .2 else {})}
                         for i in range(25)]}


def calendar(r):
    return {"kind": "calendar#events", "items": [
        {"id": f"{r.getrandbits(40):010x}", "status": "confirmed", "summary": _text(r, 2, 5).title(),
         "start": {"dateTime": _ts(r)}, "end": {"dateTime": _ts(r)},
         "attendees": [{"email": f"p{r.randint(1, 50)}@example.com", "responseStatus": "accepted"}
                       for _ in range(r.randint(1, 4))], "location": r.choice([None, "Room 4", "Zoom"])}
        for _ in range(20)]}


def files(r):
    return [{"name": f"{r.choice(['src', 'tests', 'docs'])}/{r.choice(WORDS)}_{i}.py", "type": "file",
             "size": r.randint(100, 90000), "modified": _ts(r)} for i in range(60)]


def logs(r):
    return {"took": 12, "hits": [{"timestamp": _ts(r), "level": r.choice(["INFO", "WARN", "ERROR"]),
                                  "service": r.choice(["api", "worker", "auth"]), "message": _text(r, 5, 15),
                                  "trace_id": f"{r.getrandbits(64):016x}"} for _ in range(25)]}


def products(r):
    return {"results": [{"sku": f"SKU-{r.randint(10000, 99999)}", "name": _text(r, 2, 4).title(),
                         "price": round(r.uniform(3, 400), 2), "in_stock": r.random() < .8,
                         "rating": round(r.uniform(2.5, 5), 1)} for _ in range(25)]}


def sparse(r):
    keys = [f"k{i}" for i in range(30)]
    return [{k: _text(r, 1, 2) for k in r.sample(keys, 3)} for _ in range(25)]


def short(r):
    return [{"id": 1, "name": "a"}, {"id": 2, "name": "b"}]


SHAPES = [github_issues, charges, jira, slack, calendar, files, logs, products, sparse, short]
_PIECE = re.compile(r"\w+|[^\w\s]")


def bpe_proxy(text: str) -> int:
    return len(_PIECE.findall(text))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--rows", type=int, default=25)
    a = ap.parse_args()
    r = random.Random(a.seed)
    tot = {"json": [0, 0], "min": [0, 0], "out": [0, 0]}
    print(f"{'shape':14s} {'applied':7s} {'json c/4':>8s} {'min c/4':>8s} {'table c/4':>9s} {'save':>6s} "
          f"{'vs min':>6s} {'json bpe':>8s} {'table bpe':>9s} {'save':>6s} {'vs min':>6s} lossless")
    for fn in SHAPES:
        raw = json.dumps(fn(r))
        base, _ = shape(raw, a.rows)
        val = json.loads(base.split("\n[")[0])
        mini = json.dumps(val, separators=(",", ":"), ensure_ascii=False)
        out, _ = shape(raw, a.rows, tables=True)
        applied = is_table_text(out)
        tab = tabulate(val)
        lossless = (untabulate(tab) == val) if tab is not None else None
        c = [tokens.count(base), tokens.count(mini), tokens.count(out)]
        b = [bpe_proxy(base), bpe_proxy(mini), bpe_proxy(out)]
        for key, i in (("json", 0), ("min", 1), ("out", 2)):
            tot[key][0] += c[i]
            tot[key][1] += b[i]
        print(f"{fn.__name__:14s} {str(applied):7s} {c[0]:8d} {c[1]:8d} {c[2]:9d} {1 - c[2] / c[0]:6.1%} "
              f"{1 - c[2] / c[1]:6.1%} {b[0]:8d} {b[2]:9d} {1 - b[2] / b[0]:6.1%} {1 - b[2] / b[1]:6.1%} {lossless}")
    j, m, o = tot["json"], tot["min"], tot["out"]
    print(f"{'all':14s} {'':7s} {j[0]:8d} {m[0]:8d} {o[0]:9d} {1 - o[0] / j[0]:6.1%} {1 - o[0] / m[0]:6.1%} "
          f"{j[1]:8d} {o[1]:9d} {1 - o[1] / j[1]:6.1%} {1 - o[1] / m[1]:6.1%}")


if __name__ == "__main__":
    main()
