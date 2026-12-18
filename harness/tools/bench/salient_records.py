"""Bench for result_keep_salient (tools round 79): is the record the model needs still in view after a cut?

Six kinds of listing a catalog or MCP tool returns (CI runs, pods, log lines, orders, issues, HTTP access log),
each with realistic noise: heavy-tailed durations and sizes, several statuses in normal use, free-text names.
Each list gets one "needle" at a uniformly random position:

    problem   one record with a failed status or an error field (the failed run, the crashing pod)
    outlier   one record with a number far from the rest (an order 80x the usual total)
    term      one record holding a word from the call's own arguments that the tool did not filter on
    rare      one record with an unusual status value that is not an error word ("stuck", "orphaned")
    mild      one record with a number 5 times the list's median (a slow run, not an absurd one)
    plain     one ordinary record with nothing to mark it (the model wants run #312 but the call did not say
              so): the cost side, since stand-outs take head slots
    none      no needle: what share of the 25 slots goes to records that only look unusual (false picks)

Arms: `top` keeps the first 25 records (result_shaping as before), `salient` uses result_keep_salient. The
needle counts as in view when its record is in the shaped text. Tokens are of the shaped result, tables on.

    PYTHONPATH=. python3 -m harness.tools.bench.salient_records [--trials 200]
"""
from __future__ import annotations

import argparse
import json
import math
import random

from ... import tokens
from .. import salient
from ..shaping import shape

SIZES = (50, 100, 400, 1000)
BUDGET = 25


def _lognorm(rng, mu, sigma):
    return int(math.exp(rng.gauss(mu, sigma)))


def ci_runs(rng, n):
    rows = [{"id": 9000 + i, "name": rng.choice(["build", "test", "lint", "e2e"]) + f" #{i}",
             "branch": rng.choice(["main"] * 6 + ["dev", "feature/ui", "feature/api"]),
             "conclusion": rng.choice(["success"] * 18 + ["skipped", "cancelled"]),
             "duration_s": _lognorm(rng, 5.0, 0.5)} for i in range(n)]
    return rows, "conclusion", "failure", "duration_s", "branch", {"workflow": "ci.yml"}


def pods(rng, n):
    rows = [{"name": f"web-{rng.randrange(16**6):06x}", "namespace": rng.choice(["prod"] * 4 + ["staging"]),
             "status": {"phase": rng.choice(["Running"] * 19 + ["Pending"]),
                        "restarts": rng.choice([0] * 10 + [1, 2])},
             "node": f"node-{rng.randint(1, 12)}", "age_h": _lognorm(rng, 3.0, 1.0)} for _ in range(n)]
    return rows, "status.phase", "CrashLoopBackOff", "status.restarts", "node", {"namespace": "prod"}


def logs(rng, n):
    msgs = ["request served", "cache hit", "cache miss", "user login", "job queued", "job done"]
    rows = [{"ts": f"2026-12-17T10:{i // 60 % 60:02d}:{i % 60:02d}Z", "level": rng.choice(["INFO"] * 9 + ["DEBUG"]),
             "msg": rng.choice(msgs), "latency_ms": _lognorm(rng, 3.0, 0.7)} for i in range(n)]
    return rows, "level", "ERROR", "latency_ms", "msg", {"service": "api", "since": "1h"}


def orders(rng, n):
    rows = [{"order_id": f"A{100000 + i}", "customer": f"cust-{rng.randint(1, 300)}",
             "total": round(_lognorm(rng, 4.0, 0.6) + rng.random(), 2), "currency": "USD",
             "state": rng.choice(["paid"] * 15 + ["shipped"] * 4 + ["refunded"])} for i in range(n)]
    return rows, "state", "payment_failed", "total", "customer", {"status": "any", "limit": 1000}


def issues(rng, n):
    words = ["fix", "update", "add", "remove", "flaky", "docs", "refactor", "bump", "typo", "support"]
    rows = [{"number": 4000 + i, "title": " ".join(rng.sample(words, 3)) + f" in module {rng.randint(1, 40)}",
             "state": rng.choice(["open"] * 3 + ["closed"]), "comments": _lognorm(rng, 1.0, 0.8),
             "author": f"user{rng.randint(1, 50)}"} for i in range(n)]
    return rows, "state", None, "comments", "title", {"repo": "acme/web"}


def access(rng, n):
    rows = [{"path": rng.choice(["/", "/api/items", "/api/cart", "/login", "/static/app.js"]),
             "method": rng.choice(["GET"] * 8 + ["POST"]), "status": rng.choice([200] * 30 + [304, 301]),
             "bytes": _lognorm(rng, 8.0, 1.2), "ip": f"10.0.{rng.randint(0, 9)}.{rng.randint(1, 254)}"}
            for _ in range(n)]
    return rows, "status", 502, "bytes", "path", {"host": "shop.example"}


DOMAINS = {"ci_runs": ci_runs, "pods": pods, "logs": logs, "orders": orders, "issues": issues, "access": access}


def _set(rec, dotted, value):
    keys = dotted.split(".")
    for k in keys[:-1]:
        rec = rec[k]
    rec[keys[-1]] = value


def _get(rec, dotted):
    for k in dotted.split("."):
        rec = rec[k]
    return rec


def make(rng, domain, kind, n):
    rows, status_key, bad, num_key, text_key, args = DOMAINS[domain](rng, n)
    pos = rng.randrange(n)
    args = dict(args)
    if kind == "problem":
        if bad is None:  # issues have no failed status: an error field instead
            rows[pos]["error"] = "linked CI run failed"
        else:
            _set(rows[pos], status_key, bad)
    elif kind == "outlier":
        vals = sorted(_get(r, num_key) for r in rows)
        _set(rows[pos], num_key, (vals[-1] + 1) * 80 if isinstance(vals[-1], int) else round(vals[-1] * 80, 2))
    elif kind == "mild":
        med = sorted(_get(r, num_key) for r in rows)[n // 2]
        _set(rows[pos], num_key, med * 5)
    elif kind == "term":
        word = "zephyr"
        old = _get(rows[pos], text_key)
        _set(rows[pos], text_key, f"{old} {word}" if isinstance(old, str) else word)
        args["query"] = f"{word} problems"
    elif kind == "rare":
        _set(rows[pos], status_key, "stuck" if domain != "access" else 418)
    elif kind == "plain":
        pass
    else:
        pos = None
    marker = None if pos is None else json.dumps(rows[pos], sort_keys=True)
    return rows, args, pos, marker


KINDS = ("problem", "outlier", "mild", "term", "rare", "plain", "none")


def run(trials: int, seed: int = 7, z: float = 3.5):
    rng = random.Random(seed)
    kinds = KINDS
    res = {k: {"top": [0, 0], "salient": [0, 0], "tok_top": 0, "tok_sal": 0, "false": 0, "lists": 0} for k in kinds}
    for kind in kinds:
        for t in range(trials):
            domain = list(DOMAINS)[t % len(DOMAINS)]
            n = SIZES[(t // len(DOMAINS)) % len(SIZES)]
            rows, args, pos, _ = make(rng, domain, kind, n)
            terms = salient.terms_from_args(args)
            top, _ = shape(json.dumps({"items": rows}), BUDGET, tables=True)
            sal, _ = shape(json.dumps({"items": rows}), BUDGET, tables=True,
                           picker=lambda it, b: salient.pick(it, b, terms, z=z))
            keep, why = salient.pick(rows, BUDGET, terms, z=z)
            r = res[kind]
            r["tok_top"] += tokens.count(top)
            r["tok_sal"] += tokens.count(sal)
            r["lists"] += 1
            if pos is None:
                r["false"] += len(why)
                continue
            r["top"][0] += pos < BUDGET
            r["salient"][0] += pos in keep
            r["top"][1] += 1
            r["salient"][1] += 1
    return res


def by_size(trials: int, seed: int = 11):
    rng = random.Random(seed)
    out = {}
    for n in SIZES:
        hit_top = hit_sal = total = 0
        for t in range(trials):
            domain = list(DOMAINS)[t % len(DOMAINS)]
            kind = ("problem", "outlier", "term", "rare")[t % 4]
            rows, args, pos, _ = make(rng, domain, kind, n)
            keep, _ = salient.pick(rows, BUDGET, salient.terms_from_args(args))
            hit_top += pos < BUDGET
            hit_sal += pos in keep
            total += 1
        out[n] = (hit_top / total, hit_sal / total)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=240)
    a = ap.parse_args(argv)
    res = run(a.trials)
    print(f"needle in view after a cut to {BUDGET} records ({a.trials} lists per row, sizes {SIZES}, 6 domains)")
    print(f"{'needle':9} {'top':>8} {'salient':>8} {'tokens top':>11} {'tokens sal':>11} {'false picks/list':>17}")
    for kind, r in res.items():
        top = "-" if not r["top"][1] else f"{r['top'][0] / r['top'][1]:.1%}"
        sal = "-" if not r["salient"][1] else f"{r['salient'][0] / r['salient'][1]:.1%}"
        print(f"{kind:9} {top:>8} {sal:>8} {r['tok_top'] / r['lists']:>11.0f} {r['tok_sal'] / r['lists']:>11.0f} "
              f"{r['false'] / r['lists'] if kind == 'none' else 0:>17.2f}")
    print("\nby list size (all four needle kinds):")
    for n, (t, s) in by_size(a.trials).items():
        print(f"  n={n:<5} top {t:.1%}  salient {s:.1%}")
    by_domain(a.trials)
    print("\nz threshold sweep (needle in view, salient arm; false picks per list with no needle):")
    for z in (3.0, 3.5, 4.5, 6.0):
        r = run(a.trials // 2, seed=17, z=z)
        cells = "  ".join(f"{k} {r[k]['salient'][0] / r[k]['salient'][1]:.0%}" for k in ("outlier", "mild", "plain"))
        print(f"  z={z:<4} {cells}  false {r['none']['false'] / r['none']['lists']:.2f}")


def by_domain(trials: int, seed: int = 13):
    rng = random.Random(seed)
    print("\nfalse picks per list with no needle, by domain:")
    for domain in DOMAINS:
        false = 0
        for t in range(trials // 4):
            rows, args, _, _ = make(rng, domain, "none", SIZES[t % len(SIZES)])
            _, why = salient.pick(rows, BUDGET, salient.terms_from_args(args))
            false += len(why)
        print(f"  {domain:8} {false / (trials // 4):.2f}")


if __name__ == "__main__":
    main()
