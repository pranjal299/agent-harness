"""Bench for code_search (tools round 80): find the right file from a question in words.

Corpus: a snapshot of this repository (harness/, tests/, docs/, evals/; this bench's own file and notes left
out, since they quote the questions), copied to a temporary directory so
later edits don't move the numbers. Two question sets:

    hand   24 questions written in words a user or agent would use, not the code's identifiers (for example
           "hide passwords and API keys in command output"), each with the file that answers it
    auto   one question per documented function or class in harness/ (first docstring sentence, with the
           function's own name taken out), target: the window holding its def line

Strategies (all through the real tools, output measured in tokens):

    grep_or      one grep with every content word in a case-insensitive alternation (first 50 hits shown)
    grep_chain   grep one content word at a time, longest first, up to 4 calls; found when the target shows
                 in a result of 50 hits or fewer (a longer result is cut and the agent narrows)
    search_code  one search_code call, 8 results

    PYTHONPATH=. python3 -m harness.tools.bench.code_search [--auto-limit 300]
"""
from __future__ import annotations

import argparse
import ast
import random
import re
import shutil
import tempfile
import time
from pathlib import Path

from ... import tokens
from ...config import HarnessConfig
from ..base import ToolContext
from .. import codesearch, fs

ROOT = Path(__file__).resolve().parents[3]

HAND = [
    ("stop a server process that keeps dying from being started over and over", "harness/tools/mcp_config.py"),
    ("put back test files that a shell command changed", "harness/tools/protect.py"),
    ("hide passwords and API keys in command output", "harness/tools/redact.py"),
    ("try a tool again after a temporary network failure", "harness/tools/retry.py"),
    ("show a number on only every tenth line when reading a file", "harness/tools/linenums.py"),
    ("query a saved JSON result with SQL", "harness/tools/jsonsql.py"),
    ("keep the failed CI run when a long list is shortened", "harness/tools/salient.py"),
    ("stop calling a server for a while after it fails many times in a row", "harness/tools/breaker.py"),
    ("warn when an edit leaves a Python name undefined", "harness/tools/diagnostics.py"),
    ("take back the last change made to a file", "harness/tools/undo.py"),
    ("only let shell commands reach allowed hosts on the network", "harness/tools/egress.py"),
    ("turn a tool call written inside a code block back into a real call", "harness/tools/rescue.py"),
    ("give up after the model is refused too many times", "harness/tools/denials.py"),
    ("make sure a retried payment is not sent twice", "harness/tools/ledger.py"),
    ("apply a patch whose hunks are placed by @@ context lines", "harness/tools/patch.py"),
    ("rank catalog tools for the model's query with BM25", "harness/tools/search.py"),
    ("operator commands that run before a tool call and can block it", "harness/tools/hooks.py"),
    ("replace a repeated tool result with a pointer to the earlier copy", "harness/tools/dedup.py"),
    ("mark tool output as untrusted data so instructions in it are not followed", "harness/tools/spotlight.py"),
    ("write a list of records as a compact table with one header", "harness/tools/tables.py"),
    ("pass secrets to tools without the model seeing them", "harness/tools/broker.py"),
    ("split a long command timeout into tiers for builds and tests", "harness/tools/timeouts.py"),
    ("refuse a tool call whose arguments break the configured rules", "harness/tools/policy.py"),
    ("drop fields the model did not ask for from a large MCP result", "harness/tools/result_fields.py"),
]

STOP = codesearch._STOP | {"after", "before", "not", "only", "into", "back", "make", "sure", "give", "too",
                           "many", "times", "over", "while", "them", "without", "whose", "can", "let"}


def snapshot() -> Path:
    dst = Path(tempfile.mkdtemp(prefix="cs_bench_"))
    for sub in ("harness", "tests", "docs", "evals"):
        if (ROOT / sub).exists():
            shutil.copytree(ROOT / sub, dst / sub, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    # this bench's own file holds the questions word for word, and the round's notes quote them: leave both out
    for own in (dst / "harness/tools/bench/code_search.py", dst / "docs/proposals/tools-round80.md"):
        own.unlink(missing_ok=True)
    return dst


def content_words(q: str) -> list[str]:
    ws = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9_]+", q) if w.lower() not in STOP and len(w) >= 3]
    return sorted(dict.fromkeys(ws), key=lambda w: -len(w))


def _files_in(out: str) -> list[str]:
    return [m.group(1) for m in re.finditer(r"^([^\s:]+):\d+", out, re.M)]


def _windows_in(out: str) -> list[tuple[str, int, int]]:
    return [(m.group(1), int(m.group(2)), int(m.group(3))) for m in re.finditer(r"^(\S+):(\d+)-(\d+)$", out, re.M)]


def _hit(found_file, found_lines, target):
    path, line = target
    if line is None:
        return found_file == path
    return found_file == path and found_lines is not None and found_lines[0] <= line <= found_lines[1]


def grep_or(ctx, q, target):
    ws = content_words(q)
    if not ws:
        return False, 1, 0
    out = fs.grep(ctx, {"pattern": "(?i)(" + "|".join(re.escape(w) for w in ws) + ")"})
    path, line = target
    hits = [(m.group(1), int(m.group(2))) for m in re.finditer(r"^([^\s:]+):(\d+):", out, re.M)]
    ok = any(f == path and (line is None or abs(n - line) <= 30) for f, n in hits)
    return ok, 1, tokens.count(out)


def grep_chain(ctx, q, target, max_calls=4):
    path, line = target
    spent = 0
    calls = 0
    for w in content_words(q)[:max_calls]:
        out = fs.grep(ctx, {"pattern": "(?i)" + re.escape(w)})
        calls += 1
        spent += tokens.count(out)
        if "more matches" in out or "not shown" in out:
            continue  # too broad: the agent narrows with the next word
        hits = [(m.group(1), int(m.group(2))) for m in re.finditer(r"^([^\s:]+):(\d+):", out, re.M)]
        if any(f == path and (line is None or abs(n - line) <= 30) for f, n in hits):
            return True, calls, spent
    return False, max(calls, 1), spent


def search(ctx, q, target, limit=8):
    out = codesearch.search_code(ctx, {"query": q, "limit": limit})
    ok = any(_hit(f, (a, b), target) for f, a, b in _windows_in(out))
    rank = next((i + 1 for i, (f, a, b) in enumerate(_windows_in(out)) if _hit(f, (a, b), target)), None)
    return ok, 1, tokens.count(out), rank


def auto_questions(root: Path, limit: int, seed: int = 5):
    qs = []
    for p in sorted((root / "harness").rglob("*.py")):
        if "bench" in p.parts:
            continue
        try:
            tree = ast.parse(p.read_text())
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            doc = ast.get_docstring(node)
            if not doc:
                continue
            first = re.split(r"(?<=[.!?])\s|\n\n", doc.strip(), maxsplit=1)[0]
            own = {w for w in codesearch.words(node.name)}
            ws = [w for w in re.findall(r"[A-Za-z]{3,}", first) if w.lower() not in own and w.lower() not in STOP]
            if len(ws) < 4:
                continue
            qs.append((" ".join(ws[:8]), (str(p.relative_to(root)), node.lineno)))
    random.Random(seed).shuffle(qs)
    return qs[:limit]


def run_set(ctx, qs, label):
    res = {k: [0, 0, 0] for k in ("grep_or", "grep_chain", "search_code")}
    ranks = []
    for q, target in qs:
        for name, fn in (("grep_or", grep_or), ("grep_chain", grep_chain)):
            ok, calls, tok = fn(ctx, q, target)
            r = res[name]
            r[0] += ok
            r[1] += calls
            r[2] += tok
        ok, calls, tok, rank = search(ctx, q, target)
        r = res["search_code"]
        r[0] += ok
        r[1] += calls
        r[2] += tok
        ranks.append(rank)
    n = len(qs)
    print(f"\n{label}: {n} questions")
    print(f"{'strategy':12} {'found':>8} {'calls':>6} {'tokens/q':>9}")
    for k, (ok, calls, tok) in res.items():
        print(f"{k:12} {ok / n:>8.1%} {calls / n:>6.2f} {tok / n:>9.0f}")
    top1 = sum(1 for r in ranks if r == 1) / n
    top3 = sum(1 for r in ranks if r is not None and r <= 3) / n
    print(f"search_code rank: top-1 {top1:.1%}, top-3 {top3:.1%}")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--auto-limit", type=int, default=300)
    a = ap.parse_args(argv)
    root = snapshot()
    try:
        ctx = ToolContext(workspace=root, config=HarnessConfig.full())
        t = time.time()
        idx = codesearch._index(ctx)
        idx.refresh()
        build = time.time() - t
        t = time.time()
        idx.refresh()
        again = time.time() - t
        (root / "harness" / "tools" / "salient.py").write_text((root / "harness/tools/salient.py").read_text() + "\n# x\n")
        t = time.time()
        idx.refresh()
        one = time.time() - t
        print(f"corpus: {idx.text_files} files; first index {build:.2f}s, refresh with no change {again * 1000:.0f} ms,"
              f" after one file changed {one * 1000:.0f} ms")
        run_set(ctx, [(q, (f, None)) for q, f in HAND], "hand-written questions, target = the file")
        run_set(ctx, auto_questions(root, a.auto_limit), "docstring questions (own name removed), target = the def's window")
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()
