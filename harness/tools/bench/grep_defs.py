"""Is the definition in what grep shows? (grep_definitions_first, tools round 56)

No model. The workspace is a large real tree: the Python standard library (read only; grep is
called with a plain ToolContext so nothing is written). Queries are the names of top-level
functions and classes defined once in it whose search returns more lines than grep shows
(default cap 50). For each query and pattern style, is the defining line among the shown lines?

Pattern styles, as models write them:
  word     \\bNAME\\b
  plain    NAME
  call     NAME\\(          (finds calls and the def line)

Also reported: queries the flag leaves unchanged (total under the cap, or definition already
shown), how many lines the flag put first and how many of those define the queried name, and
output tokens. A second tree, this repo, is a smaller held-out check.

    python -m harness.tools.bench.grep_defs [--queries 150] [--seed 0]
"""
from __future__ import annotations

import argparse
import ast
import random
import re
import sysconfig
from collections import Counter
from pathlib import Path

from harness import HarnessConfig, tokens
from harness.tools import fs
from harness.tools.base import ToolContext

REPO = Path(__file__).resolve().parents[3]
STYLES = {"word": lambda n: rf"\b{n}\b", "plain": lambda n: n, "call": lambda n: rf"{n}\("}


def defined_once(root: Path, glob: str = "*.py") -> dict[str, tuple[str, int, str]]:
    """name -> (relative path, line, kind) for top-level defs/classes defined exactly once."""
    seen: Counter = Counter()
    where: dict[str, tuple[str, int, str]] = {}
    for p in sorted(root.rglob(glob)):
        if fs.SKIP_DIRS & set(p.relative_to(root).parts) or "site-packages" in p.parts:
            continue
        try:
            tree = ast.parse(p.read_text())
        except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
            continue
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                seen[n.name] += 1
                where[n.name] = (str(p.relative_to(root)), n.lineno,
                                 "class" if isinstance(n, ast.ClassDef) else "def")
    return {k: v for k, v in where.items() if seen[k] == 1 and len(k) >= 4}


def line_counts(root: Path, glob: str = "*.py") -> Counter:
    """How many lines each identifier appears on, in the files grep would read (one pass)."""
    c: Counter = Counter()
    word = re.compile(r"\w+")
    for p in sorted(root.rglob(glob)):
        if fs.SKIP_DIRS & set(p.relative_to(root).parts):
            continue
        try:
            text = p.read_text(errors="replace")
        except OSError:
            continue
        for ln in text.splitlines():
            c.update(set(word.findall(ln)))
    return c


def run_tree(root: Path, n_queries: int, seed: int, glob: str = "*.py") -> dict:
    cands = defined_once(root, glob)
    counts = line_counts(root, glob)
    on = ToolContext(workspace=root, config=HarnessConfig.full())
    off = ToolContext(workspace=root, config=HarnessConfig.full().without("grep_definitions_first"))
    names = sorted(n for n in cands if counts[n] > 50)
    random.Random(seed).shuffle(names)
    res = {s: Counter() for s in STYLES}
    over = 0
    for name in names:
        if over >= n_queries:
            break
        path, line, kind = cands[name]
        base = fs.grep(off, {"pattern": STYLES["word"](name), "glob": glob})
        if "more matches not shown" not in base:
            continue  # under the cap: the flag changes nothing by design
        over += 1
        key = f"{path}:{line}:"
        for style, mk in STYLES.items():
            pat = mk(re.escape(name)) if style == "plain" else mk(name)
            a = base if style == "word" else fs.grep(off, {"pattern": pat, "glob": glob})
            b = fs.grep(on, {"pattern": pat, "glob": glob})
            r = res[style]
            r["n"] += 1
            r["off"] += key in a
            r["on"] += key in b
            r["changed"] += a != b
            r["tok_off"] += tokens.count(a)
            r["tok_on"] += tokens.count(b)
            m = re.search(r"\[(\d+) definition lines? shown first\]", b)
            if m:
                lead = b.splitlines()[:int(m.group(1))]
                r["lead"] += len(lead)
                r["lead_exact"] += sum(1 for ln in lead if fs.definition_name(ln.split(": ", 1)[1]) == name)
    return {"candidates": len(cands), "over_cap": over, "styles": res}


def show(title: str, r: dict) -> None:
    print(f"{title}: {r['candidates']} names defined once; {r['over_cap']} queries past grep's 50-line cap")
    print(f"  {'style':<7}{'n':>5}  {'def shown (off)':>15}  {'def shown (on)':>14}  {'output changed':>14}  "
          f"{'lead lines':>10}  {'lead = the def':>14}  {'tokens off/on':>13}")
    for style, c in r["styles"].items():
        n = max(c["n"], 1)
        exact = f"{c['lead_exact'] / max(c['lead'], 1):.0%}" if c["lead"] else "-"
        print(f"  {style:<7}{c['n']:>5}  {c['off'] / n:>15.1%}  {c['on'] / n:>14.1%}  {c['changed'] / n:>14.1%}  "
              f"{c['lead'] / n:>10.2f}  {exact:>14}  {c['tok_off'] / n:>6.0f}/{c['tok_on'] / n:<6.0f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--queries", type=int, default=150)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    show("stdlib", run_tree(Path(sysconfig.get_paths()["stdlib"]), a.queries, a.seed))
    show("this repo (held out)", run_tree(REPO, a.queries, a.seed))


if __name__ == "__main__":
    main()
