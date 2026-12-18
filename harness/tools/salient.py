"""Which records survive when a long JSON list is cut (flag result_keep_salient, tools round 79).

result_shaping keeps the first `result_shaping.max_items` (25) items of each long JSON list. That is the
right default for most listings, but it fails in a known way: the record the model needs (the one failed CI
run among 400, the pod in CrashLoopBackOff, the order whose total is 100x the rest, the item whose name the
model searched for and the tool did not filter on) sits past position 25 and never reaches context. Agents
almost never ask for page 2 of a cut result (production logs: "agents don't paginate"), so whatever the first
view holds is what the model works with. Headroom's JSON compressor keeps errors, outliers and boundaries by
field variance for the same reason; the "first-chunk" study found a simple keyword-overlap pick raised the
share of needed items in view from 24% (first N) to 35%.

With this flag on, a cut list of records keeps the same number of items, chosen as:

- the first few (`result_keep_salient.head`, default 40% of the budget, at least 1), so the model still sees
  the list's start and its usual shape;
- then, up to the rest of the budget, the records that stand out, in this order:
  1. records that contain a word from the call's own arguments that most records do not contain (a search
     term the tool did not filter on);
  2. records that report a problem: a status-like field (status, state, conclusion, result, outcome, level,
     severity, phase, health) whose value is an error word (failed, error, fatal, crashloopbackoff, timeout,
     ...), a non-empty error/exception field, success/ok/passed = false, a non-zero exit code, an HTTP status
     of 400 or more;
  3. records with an unusual value, most unusual first: a number far from the rest (robust z-score over 3.5
     from the median and MAD, and on a log scale too when no value is negative, as for durations and sizes),
     or a value seen once (or in at most 1% of records) in a field that holds a few categories (status, method,
     region).
- any budget the stand-outs do not use goes back to the head, so a uniform list is cut exactly as before.

Kept records stay in their original order. The note under the result says which positions were kept and why,
so the model knows the list was not cut at the top only and can page or filter for the rest. Lists of plain
values (strings, numbers) are cut at the top as before.
"""
from __future__ import annotations

import json
import math
import re
import statistics
from typing import Any

from ..config import register_flag

FLAG = register_flag("result_keep_salient", "When result_shaping cuts a long JSON list of records, keep the "
                     "records that stand out (search terms from the call, errors and failed statuses, unusual "
                     "values) in place of some of the later head items, and say which positions were kept "
                     "(first-chunk study: keyword pick 35% vs 24% needed items in view; Headroom keeps "
                     "errors/outliers)", area="tools")

STATUS_KEYS = {"status", "state", "conclusion", "result", "outcome", "level", "severity", "phase", "health",
               "loglevel", "log_level", "reason"}
BAD_WORDS = {"error", "errored", "failed", "failure", "fail", "fatal", "critical", "crit", "crashloopbackoff",
             "crashed", "crash", "timeout", "timed_out", "timedout", "rejected", "denied", "unhealthy", "degraded",
             "warn", "warning", "panic", "exception", "oomkilled", "evicted", "imagepullbackoff", "errimagepull",
             "aborted", "broken", "down", "unavailable", "invalid", "refused", "lost", "dead", "unreachable",
             "action_required", "startup_failure"}
ERROR_KEYS = {"error", "errors", "exception", "err", "failure", "stack", "stacktrace", "traceback",
              "error_message", "errormessage", "failure_reason"}
FALSE_IS_BAD = {"success", "ok", "passed", "healthy", "ready", "succeeded", "available", "valid"}
EXIT_KEYS = {"exit_code", "exitcode", "returncode", "return_code", "exit_status"}
HTTP_KEYS = {"status_code", "statuscode", "http_status", "httpstatus", "response_code", "code"}
STOP = {"the", "and", "for", "with", "from", "that", "this", "all", "any", "true", "false", "none", "null",
        "desc", "asc", "json", "detailed", "concise", "open", "list", "get", "show", "find", "per", "page"}
_WORD = re.compile(r"[a-z0-9][a-z0-9_.\-]{2,}")


def _fields(rec: dict, depth: int = 0):
    """(key, value) pairs of a record and of its nested objects, one level down."""
    for k, v in rec.items():
        yield str(k).lower(), v
        if isinstance(v, dict) and depth < 1:
            yield from _fields(v, depth + 1)


def _bad_word(v: Any) -> bool:
    if not isinstance(v, str):
        return False
    s = v.strip().lower().replace(" ", "_")
    return s in BAD_WORDS or any(w in BAD_WORDS for w in re.split(r"[^a-z0-9]+", s) if w)


def problem(rec: dict) -> bool:
    for k, v in _fields(rec):
        if k in STATUS_KEYS and _bad_word(v):
            return True
        if k in ERROR_KEYS and v not in (None, "", [], {}, False, 0):
            return True
        if k in FALSE_IS_BAD and v is False:
            return True
        if k in EXIT_KEYS and isinstance(v, int) and not isinstance(v, bool) and v != 0:
            return True
        if (k in HTTP_KEYS or k == "status") and isinstance(v, int) and not isinstance(v, bool) and 400 <= v <= 599:
            return True
    return False


def _flat(rec: dict) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in rec.items():
        if isinstance(v, dict):
            for k2, v2 in v.items():
                out[f"{k}.{k2}"] = v2
        else:
            out[str(k)] = v
    return out


def unusual(records: list[dict], z: float = 3.5) -> dict[int, float]:
    """{index: score} of records with a number far from the rest or a rare value in a mostly uniform field.

    Numbers: robust z-score from the median and MAD; when no value is negative, the smaller of the raw and the
    log-scale score (durations, sizes and totals are heavy-tailed, so a raw scale alone flags their normal tail,
    and a log scale alone flags the first few of a run of ids). A field whose MAD is 0
    (nearly all one value) and any text field with few distinct values (at most 12, and at most a fifth of the
    records) are treated as categories: a value seen once, or in at most 1% of records, stands out."""
    flats = [_flat(r) for r in records]
    n = len(flats)
    keys: dict[str, int] = {}
    for f in flats:
        for k in f:
            keys[k] = keys.get(k, 0) + 1
    hits: dict[int, float] = {}

    def add(i: int, score: float) -> None:
        hits[i] = max(hits.get(i, 0.0), score)

    def categories(vals: list[tuple[int, Any]]) -> None:
        freq: dict[Any, int] = {}
        for _, v in vals:
            freq[v] = freq.get(v, 0) + 1
        top = max(freq.values())
        if len(freq) == 1 or len(freq) > max(12, 0.05 * len(vals)) or len(freq) > 0.2 * len(vals):
            return  # one value, or too many to be categories (names, ids, free text)
        rare = max(1, int(0.01 * len(vals)))
        for i, v in vals:
            if freq[v] <= rare and freq[v] < top:
                add(i, 10.0 if freq[v] == 1 else 5.0)

    for k, count in keys.items():
        if count < 0.8 * n or n < 8:
            continue
        vals = [(i, f.get(k)) for i, f in enumerate(flats) if k in f]
        nums = [(i, float(v)) for i, v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
        if len(nums) >= 0.8 * len(vals):
            scores = _robust_z([x for _, x in nums])
            if scores is None:
                categories(nums)
            else:
                for (i, _), score in zip(nums, scores):
                    if score > z:
                        add(i, score)
            continue
        strs = [(i, v) for i, v in vals if isinstance(v, str) and len(v) <= 60]
        if len(strs) >= 0.8 * len(vals):
            categories(strs)
    return hits


def _z(xs: list[float]) -> list[float] | None:
    med = statistics.median(xs)
    mad = statistics.median(abs(x - med) for x in xs)
    return None if mad == 0 else [abs(x - med) / (1.4826 * mad) for x in xs]


def _robust_z(xs: list[float]) -> list[float] | None:
    """Robust z-scores; for fields with no negative values, the smaller of the raw and log-scale scores, so a
    heavy tail (durations, sizes) and a run of small ids are not called unusual. None when the MAD is 0."""
    raw = _z(xs)
    if raw is None or any(x < 0 for x in xs):
        return raw
    logs = _z([math.log1p(x) for x in xs])
    return raw if logs is None else [min(a, b) for a, b in zip(raw, logs)]


def terms_from_args(args: Any) -> set[str]:
    words: set[str] = set()

    def walk(v: Any) -> None:
        if isinstance(v, str):
            words.update(w for w in _WORD.findall(v.lower()) if w not in STOP)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(args)
    return words


def matching(records: list[dict], terms: set[str], max_share: float = 0.3) -> dict[int, int]:
    """{index: number of call-argument words in the record}, counting only words most records lack."""
    if not terms:
        return {}
    texts = [json.dumps(r, default=str).lower() for r in records]
    useful = [t for t in terms if 0 < sum(t in x for x in texts) <= max(1, max_share * len(texts))]
    out: dict[int, int] = {}
    for i, x in enumerate(texts):
        n = sum(t in x for t in useful)
        if n:
            out[i] = n
    return out


def pick(items: list, budget: int, terms: set[str] | None = None, head: int | None = None,
         z: float = 3.5) -> tuple[list[int], dict[int, str]]:
    """(kept indexes in order, {index: reason}) for a list cut to `budget` items."""
    n = len(items)
    if n <= budget:
        return list(range(n)), {}
    recs = [i for i, x in enumerate(items) if isinstance(x, dict)]
    if budget < 2 or len(recs) < 0.8 * n:
        return list(range(budget)), {}
    head = max(1, min(budget, int(budget * 0.4) if head is None else head))
    records = [items[i] for i in recs]
    term_hits = matching(records, terms or set())
    odd = unusual(records, z)
    ranked: list[tuple[float, int, str]] = []
    for j, i in enumerate(recs):
        if i < head:
            continue
        if j in term_hits:
            ranked.append((0 - term_hits[j], i, "matches your arguments"))
        elif problem(items[i]):
            ranked.append((10, i, "error or failed status"))
        elif j in odd:
            ranked.append((20 - min(odd[j], 9.99), i, "unusual value"))
    ranked.sort()
    chosen = {i: why for _, i, why in ranked[: budget - head]}
    keep = sorted(set(range(head)) | set(chosen))
    i = head
    while len(keep) < budget and i < n:  # stand-outs left room: fill from the top as before
        if i not in chosen:
            keep.append(i)
        i += 1
    keep = sorted(set(keep))[:budget]
    return keep, {i: chosen[i] for i in keep if i in chosen}


def describe(n: int, keep: list[int], why: dict[int, str]) -> str:
    """One sentence on what a cut list kept, with 1-based positions."""
    run = 0
    while run < len(keep) and keep[run] == run:
        run += 1
    groups: dict[str, list[int]] = {}
    for i in keep[run:]:
        groups.setdefault(why.get(i, "next"), []).append(i + 1)
    text = {"matches your arguments": "with words from your arguments", "error or failed status":
            "with an error or failed status", "unusual value": "with an unusual value", "next": "next in order"}
    parts = [f"{len(v)} {text[k]} (position{'s' if len(v) > 1 else ''} {_ranges(v)})" for k, v in groups.items()]
    return f"showing {len(keep)} of {n}: the first {run}" + "".join(", " + p for p in parts)


def _ranges(pos: list[int], limit: int = 12) -> str:
    out: list[str] = []
    start = prev = pos[0]
    for p in pos[1:] + [None]:
        if p is not None and p == prev + 1:
            prev = p
            continue
        out.append(str(start) if start == prev else f"{start}-{prev}")
        if p is not None:
            start = prev = p
    if len(out) > limit:
        out = out[:limit] + [f"and {len(out) - limit} more"]
    return ", ".join(out)
